from django.db import models
from django.utils import timezone

from .constants import (
    INCREMENTO_MINUTOS,
    PRECO_POR_INCREMENTO_MINUTOS,
    valor_para_tempo_minutos,
)


class Preso(models.Model):
    """Aluno preso na brincadeira da cadeia da festa junina.

    - hora_prisao é automática no cadastro.
    - solta_prevista é calculada no cadastro (hora_prisao + tempo_minutos) e
      ajustada pelos botões -1 min/+5 min do painel (passo assimétrico, ver
      AJUSTE_MENOS_MINUTOS/AJUSTE_MAIS_MINUTOS em constants.py). Armazenar o
      instante absoluto (em vez de um delta) permite ressuscitar um cartão já
      expirado: +5 min a partir de "agora".
    - hora_solto fica nula enquanto o preso está cumprindo o tempo; ao ser
      solto, registra o momento da soltura.
    - valor é calculado a partir de tempo_minutos no cadastro. Depois disso,
      só o botão de AUMENTAR tempo (+5 min) soma ao valor (mais um incremento
      pago); o de DIMINUIR (-1 min) é cortesia — mexe só no cronômetro, nunca
      reduz o valor já cobrado nem o total arrecadado.
    """

    nome = models.CharField("Nome do aluno", max_length=120)
    serie = models.CharField("Série/turma", max_length=60, help_text="Ex.: 3º TDS")

    # Tempo de prisão escolhido no cadastro (em minutos, múltiplo de 5).
    tempo_minutos = models.PositiveIntegerField("Tempo de prisão (min)")

    # Instante absoluto previsto para a soltura. É o referencial do
    # cronômetro no painel. Ajustada pelos botões -1/+1.
    solta_prevista = models.DateTimeField(
        "Soltura prevista", null=True, blank=True, editable=False
    )

    valor = models.DecimalField(
        "Valor a pagar (R$)",
        max_digits=7,
        decimal_places=2,
        editable=False,
        help_text="Calculado automaticamente a partir do tempo de prisão.",
    )

    hora_prisao = models.DateTimeField("Hora da prisão", auto_now_add=True)
    hora_solto = models.DateTimeField("Hora da soltura", null=True, blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-hora_prisao"]
        verbose_name = "preso"
        verbose_name_plural = "presos"

    def __str__(self):
        estado = "solto" if self.hora_solto else "preso"
        return f"{self.nome} ({self.serie}) — {estado}"

    def save(self, *args, **kwargs):
        # Valor calculado a partir do tempo pago. No cadastro (valor ainda
        # vazio) é derivado do tempo inicial; nos ajustes via painel, o
        # valor já vem recalculado por ajustar_minutos().
        if self.valor is None or self.valor == 0:
            self.valor = valor_para_tempo_minutos(self.tempo_minutos)
        # No primeiro save (sem solta_prevista), calcula a partir da prisão.
        # OBS.: hora_prisao é auto_now_add, então só é atribuído dentro de
        # super().save(). No primeiro save ele ainda é None aqui, por isso
        # usamos timezone.now() como referência nesse caso.
        if self.solta_prevista is None:
            from datetime import timedelta

            base = self.hora_prisao if self.hora_prisao is not None else timezone.now()
            self.solta_prevista = base + timedelta(minutes=self.tempo_minutos)
        super().save(*args, **kwargs)

    def ajustar_minutos(self, delta_minutos: int) -> None:
        """Ajusta o tempo pago em ±delta_minutos (tipicamente -1 ou +5, ver
        AJUSTE_MENOS_MINUTOS/AJUSTE_MAIS_MINUTOS em constants.py).

        Movimenta `solta_prevista` no mesmo delta. Regra para o alvo absoluto:
        se já expirou (solta_prevista no passado) e o delta é positivo, o novo
        alvo é 'agora + delta'; para delta negativo em cartão já zerado, o
        alvo permanece no passado (cartão continua zerado no painel).

        O `tempo_minutos` sempre acompanha o ajuste (nunca negativo), mas o
        `valor` só sobe quando delta_minutos é positivo (mais um incremento
        pago) — diminuir tempo é cortesia e não retira do valor já cobrado
        nem do total arrecadado.
        """
        from datetime import timedelta

        agora = timezone.now()
        if delta_minutos == 0:
            return
        if self.solta_prevista is None:
            self.solta_prevista = agora
        if self.solta_prevista <= agora:
            # Já expirado.
            if delta_minutos > 0:
                self.solta_prevista = agora + timedelta(minutes=delta_minutos)
            # delta < 0: mantém no passado (continua zerado).
        else:
            self.solta_prevista = self.solta_prevista + timedelta(
                minutes=delta_minutos
            )
            # Não deixa o alvo recuar para antes de agora.
            if self.solta_prevista < agora:
                self.solta_prevista = agora

        self.tempo_minutos = max(0, self.tempo_minutos + delta_minutos)

        if delta_minutos > 0:
            incrementos = delta_minutos // INCREMENTO_MINUTOS
            self.valor = round(
                float(self.valor) + incrementos * PRECO_POR_INCREMENTO_MINUTOS, 2
            )

    @property
    def is_solto(self) -> bool:
        return self.hora_solto is not None


# Constante reexportada para conveniência de templates/admin.
PRECO_UNITARIO = PRECO_POR_INCREMENTO_MINUTOS
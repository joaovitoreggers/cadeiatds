from django.db import models
from django.utils import timezone

from .constants import PRECO_POR_INCREMENTO_MINUTOS, valor_para_tempo_minutos


class Preso(models.Model):
    """Aluno preso na brincadeira da cadeia da festa junina.

    - hora_prisao é automática no cadastro.
    - solta_prevista é calculada no cadastro (hora_prisao + tempo_minutos) e
      ajustada pelos botões -1/+1 do painel. Armazenar o instante absoluto
      (em vez de um delta) permite ressuscitar um cartão já expirado: +1 min
      a partir de "agora".
    - hora_solto fica nula enquanto o preso está cumprindo o tempo; ao ser
      solto, registra o momento da soltura.
    - valor é calculado a partir de tempo_minutos. Ajustes dos botões +/- do
      painel (em incrementos de 5 min) alteram `tempo_minutos` e recalculam
      o valor — ou seja, o valor cobrado acompanha o tempo pago.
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
        """Ajusta o tempo pago em ±delta_minutos (sempre múltiplo de 5).

        Movimenta `solta_prevista` no mesmo delta. Regra para o alvo absoluto:
        se já expirou (solta_prevista no passado) e o delta é positivo, o novo
        alvo é 'agora + delta'; para delta negativo em cartão já zerado, o
        alvo permanece no passado (cartão continua zerado no painel).

        O tempo efetivo (`tempo_minutos`) e o `valor` acompanham o ajuste —
        cada incremento de 5 minutos adiciona/remove o preço correspondente
        ao total pago. O tempo nunca fica negativo.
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
            # Não deixa o alvo recuar para antes de agora via -5.
            if self.solta_prevista < agora:
                self.solta_prevista = agora

        # Tempo pago efetivo (múltiplo de INCREMENTO_MINUTOS) e valor
        # recalculado a partir dele — nunca negativos.
        self.tempo_minutos = max(0, self.tempo_minutos + delta_minutos)
        self.valor = valor_para_tempo_minutos(self.tempo_minutos)

    @property
    def is_solto(self) -> bool:
        return self.hora_solto is not None


# Constante reexportada para conveniência de templates/admin.
PRECO_UNITARIO = PRECO_POR_INCREMENTO_MINUTOS
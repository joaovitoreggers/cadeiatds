"""Constantes de negócio da brincadeira da cadeia.

Centralizar aqui facilita alterar regras sem espalhar números mágicos pelo
código. Para mudar o preço cobrado, ajuste apenas PRECO_POR_INCREMENTO_MINUTOS
ou INCREMENTO_MINUTOS.
"""

# Tempo mínimo de prisão e o passo dos incrementos (5, 10, 15, 20, ... min).
INCREMENTO_MINUTOS = 5

# Valor cobrado por cada incremento de tempo definido acima.
# Ex.: com 5 min / R$5,00 -> 5 min custam R$5,00; 20 min custam R$20,00.
PRECO_POR_INCREMENTO_MINUTOS = 5.00

# Passo dos botões de ajuste de tempo no painel. Assimétrico de propósito:
# diminuir (AJUSTE_MENOS_MINUTOS) é cortesia — só mexe no cronômetro, nunca
# no valor já cobrado nem no total arrecadado. Aumentar (AJUSTE_MAIS_MINUTOS)
# soma mais um incremento pago (por isso é igual a INCREMENTO_MINUTOS — cada
# +5 min cobra exatamente PRECO_POR_INCREMENTO_MINUTOS a mais). Ver
# Preso.ajustar_minutos() em models.py.
AJUSTE_MENOS_MINUTOS = 1
AJUSTE_MAIS_MINUTOS = 5

# Quantidade de presos exibidos no ranking lateral do painel (por tempo de
# prisão). Considera todos os presos já cadastrados, soltos ou não.
RANKING_TOP_N = 5

# Opções de tempo oferecidas no formulário de cadastro (em minutos).
TEMPOS_MINUTOS_CHOICES = [
    (5, "5 minutos"),
    (10, "10 minutos"),
    (15, "15 minutos"),
    (20, "20 minutos"),
    (25, "25 minutos"),
    (30, "30 minutos"),
    (45, "45 minutos"),
    (60, "1 hora"),
]


def valor_para_tempo_minutos(minutos: int) -> float:
    """Calcula o valor a pagar a partir do tempo de prisão (em minutos).

    Regra: R$ PRECO_POR_INCREMENTO_MINUTOS a cada INCREMENTO_MINUTOS minutos.
    """
    if minutos is None or minutos < 0:
        return 0.0
    incrementos = minutos // INCREMENTO_MINUTOS
    return round(float(incrementos * PRECO_POR_INCREMENTO_MINUTOS), 2)
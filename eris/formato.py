# componente: formato v1 (fonte: Project-GAIA/componentes/formato.py; atualizar com scripts/componentes.py)
"""Número no formato brasileiro: ponto a cada 3 casas e vírgula no decimal.

Só para o texto que o usuário lê ou ouve. Log, JSON, banco, argumento de
programa e conta continuam com o número cru. Ano, porta, versão, ID e
coordenada também não passam por aqui.

    numero(1234567)               "1.234.567"
    numero(3.14159, 2)            "3,14"
    numero(80.0, 1, zeros=False)  "80"
    reais(-1234.5)                "-R$ 1.234,50"

Componente do ecossistema (`Project-GAIA/docs/COMPONENTES.md`): cada projeto
leva uma cópia idêntica, sem pacote compartilhado. Mudança se faz na fonte e
se espalha com `scripts/componentes.py`.
"""

_TROCA = str.maketrans(",.", ".,")


def numero(valor, casas=0, zeros=True):
    """`casas` decimais, arredondando; `zeros=False` tira os zeros do fim ("80", não "80,0")."""
    texto = f"{valor:,.{casas}f}"
    if casas and not zeros:
        texto = texto.rstrip("0").rstrip(".")
    if texto.strip("-0,.") == "":   # -0,04 com uma casa é zero, sem sinal
        texto = texto.lstrip("-")
    return texto.translate(_TROCA)


def reais(valor, casas=2):
    texto = numero(valor, casas)
    return f"-R$ {texto[1:]}" if texto.startswith("-") else f"R$ {texto}"

# -*- coding: utf-8 -*-
"""Watchdog do ERIS - sobe `python -m eris.main [musica]` como subprocesso,
monitora se caiu, e reinicia automaticamente com BACKOFF EXPONENCIAL se a
causa for persistente (mesmo padrão/motivo de `Project G.A.I.A/assistant/
scripts/watchdog.py`, recomendação de HoppouAI/ProjectGabriel-Remastered).

2026-08-30, pedido do usuário: "o bot de musica ficava caindo direto [durante
a extração do Colecionador pro Project PANDORA]. Quero evitar isso tbm" -
antes disso, nada supervisionava nenhum dos 2 papéis do ERIS; um crash saía
sem avisar ninguém e o bot ficava fora do ar até alguém notar e subir de
novo manualmente.

Convenção de código de saída (EXIT_CODE_* abaixo, usados em `eris/tray.py` e
`eris/main.py`) - IDÊNTICA à da GAIA de propósito, pra qualquer um que já
conhece o padrão de lá reconhecer na hora:
- EXIT_CODE_REINICIAR: pedido explícito de reinício (tray local do
  "principal", ou comando remoto "REINICIAR" recebido pelo "musica" via
  `PORTA_CONTROLE_MUSICA`) - reinicia IMEDIATAMENTE (sem esperar backoff,
  que reseta pro valor inicial), já que não foi uma falha.
- EXIT_CODE_FECHAR: usuário pediu pra desligar de vez (tray local ou
  comando remoto "FECHAR") - watchdog não reinicia, encerra também.
- qualquer outro código (crash, exceção não tratada, kill externo): espera
  (backoff), reinicia sozinho e grava o motivo (`explicar_saida`).

Roda escondido via pythonw.exe, pelo `iniciar_eris.bat` ou pela GAIA, e os
dois descartam a saída. Por isso `_log` grava direto em `watchdog_<papel>.log`,
na pasta de logs (de 12/11 a 08/12 de 2026 os reinícios ficaram sem causa
registrada). O `.bat` não pode redirecionar para esse arquivo: o `>>` do cmd
o abre sem compartilhar escrita e o `_log` falhava (0.13.3).
A saída do PRÓPRIO ERIS (stdout/stderr do
subprocesso supervisionado) já vai pro `AAAA-MM-DD.log` de dentro dele
mesmo (`eris/main.py::_ativar_log`), então o Popen aqui não precisa
capturar/redirecionar isso de novo - só descarta (`DEVNULL`)."""
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime

from eris.config import PASTA_LOGS

EXIT_CODE_REINICIAR = 42
EXIT_CODE_FECHAR = 43

BACKOFF_INICIAL_SEGUNDOS = 5
BACKOFF_MAXIMO_SEGUNDOS = 300
BACKOFF_MULTIPLICADOR = 3
# 🔥 Mesmo raciocínio do watchdog da GAIA - se o ERIS ficou de pé por mais
# tempo que isso antes de cair, não foi um crash-loop; reseta o backoff pro
# valor inicial, senão uma falha rara isolada deixaria os restarts futuros
# sempre lentos, mesmo meses depois.
DURACAO_MINIMA_PARA_RESETAR_BACKOFF_SEGUNDOS = 60

PASTA_PROJETO = os.path.dirname(os.path.abspath(__file__))
PASTA_PROJETO = os.path.dirname(PASTA_PROJETO)


# O que cada código diz sobre quem encerrou o processo. Os 23 reinícios com
# código 15 de 10 a 24/12/2026 coincidiram, todos, com a volta dos outros
# satélites: era o "Reiniciar tudo" da GAIA, nunca uma queda do bot.
_MOTIVOS_DE_SAIDA = {
    0: "a conexão com o Discord terminou sem ninguém pedir",
    1: "exceção do Python (traceback no log do dia) ou taskkill",
    15: "encerrado por outro programa, como o \"Reiniciar tudo\" da GAIA",
    0xFFFFFFFF: "encerrado à força pelo PowerShell (Stop-Process)",
    0x40010004: "o Windows encerrou a sessão",
    0xC000013A: "o console do processo foi fechado",
}
_PRIMEIRO_CODIGO_NATIVO = 0xC0000000


def explicar_saida(papel, codigo):
    codigo &= 0xFFFFFFFF
    if codigo in _MOTIVOS_DE_SAIDA:
        return _MOTIVOS_DE_SAIDA[codigo]
    if codigo >= _PRIMEIRO_CODIGO_NATIVO:
        return f"queda nativa 0x{codigo:08X} (pilha em crash_{papel}.log)"
    return "motivo desconhecido"


def _papel_do_argv():
    return "musica" if len(sys.argv) > 1 and sys.argv[1].strip().lower() == "musica" else "principal"


def _log(papel, mensagem):
    """Uma linha com data e hora em `watchdog_<papel>.log`, para cruzar com
    o `AAAA-MM-DD.log` do próprio ERIS. Falha ao gravar nunca derruba o
    watchdog."""
    linha = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {mensagem}\n"
    try:
        os.makedirs(PASTA_LOGS, exist_ok=True)
        with open(os.path.join(PASTA_LOGS, f"watchdog_{papel}.log"), "a", encoding="utf-8") as arquivo:
            arquivo.write(linha)
    except OSError:
        pass


def supervisionar(papel, dormir=time.sleep):
    argv = [sys.executable, "-m", "eris.main"]
    if papel == "musica":
        argv.append("musica")

    def _log_papel(mensagem):
        _log(papel, mensagem)

    backoff = BACKOFF_INICIAL_SEGUNDOS
    _log_papel(f"[SISTEMA] Watchdog iniciado - supervisionando ERIS (papel \"{papel}\")")

    while True:
        inicio = time.time()
        processo = subprocess.Popen(
            argv, cwd=PASTA_PROJETO,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        codigo = processo.wait()
        duracao = time.time() - inicio
        _log_papel(f"[SISTEMA] ERIS (papel \"{papel}\") terminou (código {codigo}) depois de {duracao:.0f}s.")

        if codigo == EXIT_CODE_FECHAR:
            _log_papel("[SISTEMA] Fechamento pedido - watchdog encerrando.")
            return

        if duracao >= DURACAO_MINIMA_PARA_RESETAR_BACKOFF_SEGUNDOS:
            backoff = BACKOFF_INICIAL_SEGUNDOS

        if codigo == EXIT_CODE_REINICIAR:
            _log_papel("[SISTEMA] Reinício pedido - subindo de novo agora (sem esperar backoff).")
            continue

        _log_papel(f"[SISTEMA] Motivo: {explicar_saida(papel, codigo)}. Religando em {backoff}s.")
        dormir(backoff)
        backoff = min(backoff * BACKOFF_MULTIPLICADOR, BACKOFF_MAXIMO_SEGUNDOS)


def main():
    """Ninguém lê a saída do watchdog (o `.bat` e a GAIA a mandam para o
    nada), então uma exceção dele vai com o traceback para o próprio log."""
    papel = _papel_do_argv()
    try:
        supervisionar(papel)
    except Exception:
        _log(papel, f"[SISTEMA] Watchdog caiu:\n{traceback.format_exc()}")
        raise


if __name__ == "__main__":
    main()

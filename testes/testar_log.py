"""O log do processo de verdade: um Python à parte liga o log do `eris.main`
numa pasta temporária, sem conectar ao Discord."""
import datetime
import os
import re
import subprocess
import sys

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TOKEN = "M" * 26 + "." + "G" * 6 + "." + "h" * 38
_LINHA = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} (INFO|WARNING|ERROR|CRITICAL) [\w.]+: ")


def _log_gerado(tmp_path, codigo):
    antigo = datetime.date.today() - datetime.timedelta(days=40)
    pasta = tmp_path / "Ecossistema" / "ERIS" / "Logs"
    pasta.mkdir(parents=True)
    (pasta / f"{antigo.isoformat()}.log").write_text("velho", encoding="utf-8")
    (pasta / "watchdog_principal.log").write_text("fica", encoding="utf-8")
    saida = subprocess.run(
        [sys.executable, "-c", "from eris import main\nmain._ativar_log()\n" + codigo],
        cwd=_RAIZ, env={**os.environ, "LOCALAPPDATA": str(tmp_path), "PYTHONPATH": _RAIZ},
        capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    assert sorted(p.name for p in pasta.iterdir()) == [f"{datetime.date.today().isoformat()}.log", "watchdog_principal.log"]
    return saida.returncode, (pasta / f"{datetime.date.today().isoformat()}.log").read_text(encoding="utf-8")


def testar_linhas_no_padrao_com_nivel_e_sem_segredo(tmp_path):
    codigo, texto = _log_gerado(tmp_path, (
        "import logging\n"
        "print(' [ERIS] pronto')\n"
        "print(' [ERIS] World Boss falhou ao aparecer em 1')\n"
        "from pandora.registro import log\n"
        "log.warning(' [ERIS] aviso do pandora: não consegui')\n"
        "logging.getLogger('discord.gateway').info('ruído do gateway')\n"
        f"raise RuntimeError('token {_TOKEN}')\n"
    ))
    linhas = texto.splitlines()
    assert codigo == 1
    assert " INFO print:  [ERIS] pronto" in linhas[0]
    assert " WARNING print:  [ERIS] World Boss falhou" in linhas[1]
    assert " WARNING print:  [ERIS] aviso do pandora" in linhas[2]
    assert all(_LINHA.match(linha) for linha in linhas[:4])
    assert "ruído do gateway" not in texto
    assert "CRITICAL" in linhas[3] and "RuntimeError" in texto
    assert _TOKEN not in texto and "[SEGREDO REMOVIDO]" in texto

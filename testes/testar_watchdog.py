import pytest

from eris import watchdog


@pytest.fixture(autouse=True)
def _log_temporario(monkeypatch, tmp_path):
    monkeypatch.setattr(watchdog, "PASTA_LOGS", str(tmp_path))


class _ProcessoFalso:
    def __init__(self, codigo):
        self.codigo = codigo

    def wait(self):
        return self.codigo


def _rodar(monkeypatch, codigos, duracoes):
    codigos, duracoes, esperas, argvs = list(codigos), list(duracoes), [], []
    relogio = [0.0]

    def popen(argv, **_):
        argvs.append(argv)
        relogio[0] += duracoes.pop(0)
        return _ProcessoFalso(codigos.pop(0))

    monkeypatch.setattr(watchdog.subprocess, "Popen", popen)
    monkeypatch.setattr(watchdog.time, "time", lambda: relogio[0])
    watchdog.supervisionar("musica", dormir=esperas.append)
    return esperas, argvs


def testar_crash_seguido_aumenta_backoff_e_fechar_encerra(monkeypatch):
    esperas, argvs = _rodar(monkeypatch, [1, 1, 1, watchdog.EXIT_CODE_FECHAR], [1, 1, 1, 1])
    assert esperas == [5, 15, 45]
    assert argvs[0][-1] == "musica"


def testar_reiniciar_nao_espera(monkeypatch):
    esperas, _ = _rodar(monkeypatch, [watchdog.EXIT_CODE_REINICIAR, watchdog.EXIT_CODE_FECHAR], [1, 1])
    assert esperas == []


def testar_rodar_muito_tempo_reseta_backoff(monkeypatch):
    longo = watchdog.DURACAO_MINIMA_PARA_RESETAR_BACKOFF_SEGUNDOS
    esperas, _ = _rodar(monkeypatch, [1, 1, 1, watchdog.EXIT_CODE_FECHAR], [1, 1, longo, 1])
    assert esperas == [5, 15, 5]


def testar_log_vai_para_arquivo_proprio(monkeypatch, tmp_path):
    _rodar(monkeypatch, [1, watchdog.EXIT_CODE_FECHAR], [1, 1])
    linhas = (tmp_path / "watchdog_musica.log").read_text(encoding="utf-8").splitlines()
    assert "terminou (código 1)" in linhas[1]
    assert linhas[-1].endswith("watchdog encerrando.")


def testar_queda_do_watchdog_vai_com_traceback(monkeypatch, tmp_path):
    def popen(*_, **__):
        raise OSError("sem python")

    monkeypatch.setattr(watchdog.subprocess, "Popen", popen)
    monkeypatch.setattr(watchdog.sys, "argv", ["watchdog"])
    with pytest.raises(OSError):
        watchdog.main()
    texto = (tmp_path / "watchdog_principal.log").read_text(encoding="utf-8")
    assert "Watchdog caiu" in texto and "OSError: sem python" in texto

"""Ponte HTTP de verdade, em porta livre e com bancos temporários."""
import json
import logging
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest

from eris import api_bridge
from pandora import db as colecao_db
from pandora.db import nucleo


@pytest.fixture
def ponte(tmp_path, monkeypatch):
    monkeypatch.setattr(nucleo, "CAMINHO_BANCO", str(tmp_path / "pandora.db"))
    monkeypatch.setattr(nucleo, "PASTA_DADOS", str(tmp_path), raising=False)
    colecao_db.inicializar()
    assert (tmp_path / "pandora.db").exists(), "o teste nunca pode tocar no banco real"
    servidor = api_bridge._Servidor(("127.0.0.1", 0), api_bridge._API)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield servidor.server_address[1]
    servidor.shutdown()
    servidor.server_close()


def _get(porta, caminho):
    with urllib.request.urlopen(f"http://127.0.0.1:{porta}{caminho}", timeout=5) as resposta:
        return json.loads(resposta.read())


def _post(porta, caminho, corpo):
    pedido = urllib.request.Request(f"http://127.0.0.1:{porta}{caminho}", json.dumps(corpo).encode("utf-8"), method="POST")
    with urllib.request.urlopen(pedido, timeout=5) as resposta:
        return resposta.status


def testar_config_do_colecionador_le_e_salva_no_pandora(ponte):
    padrao = _get(ponte, "/colecao_config/123")
    assert "rolls_por_ciclo" in padrao
    novo = padrao["rolls_por_ciclo"] + 7
    assert _post(ponte, "/colecao_config", {"guild_id": "123", "campo": "rolls_por_ciclo", "valor": novo}) == 200
    assert _get(ponte, "/colecao_config/123")["rolls_por_ciclo"] == novo


def testar_config_do_colecionador_recusa_campo_desconhecido(ponte):
    with pytest.raises(urllib.error.HTTPError) as erro:
        _post(ponte, "/colecao_config", {"guild_id": "123", "campo": "nao_existe", "valor": 1})
    assert erro.value.code == 400


def testar_conexao_derrubada_vira_uma_linha_sem_traceback(ponte, caplog):
    with caplog.at_level(logging.INFO, logger="eris.api_bridge"):
        conexao = socket.create_connection(("127.0.0.1", ponte))
        # SO_LINGER com zero: fecha com RST, como um processo morto no meio.
        conexao.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\x01\x00\x00\x00")
        conexao.close()
        limite = time.time() + 5
        while not caplog.records and time.time() < limite:
            time.sleep(0.02)
    assert [r.levelname for r in caplog.records] == ["INFO"]
    assert caplog.records[0].exc_info is None

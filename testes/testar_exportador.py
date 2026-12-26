"""Exportador de canal: período, limite e anexos, com a API do Discord simulada."""
import json
from datetime import datetime, timedelta

import pytest

from eris.core import exportador

DIA = datetime(2026, 12, 1)


class Resposta:
    def __init__(self, dados=None, conteudo=b"", status=200):
        self.status_code, self._dados, self._conteudo, self.text = status, dados, conteudo, ""

    def json(self):
        return self._dados

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError(self.status_code)

    def iter_content(self, _tamanho):
        yield self._conteudo

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


@pytest.fixture
def canal(monkeypatch, tmp_path):
    """Dez dias com 30 mensagens cada (uma a cada 48 min), da mais nova para a mais antiga."""
    mensagens = [
        {"id": str(exportador._id_do_instante(DIA + timedelta(days=d, minutes=48 * n)) + n), "content": f"{d + 1}/{n}", "attachments": []}
        for d in range(10) for n in range(30)
    ][::-1]
    pedidos = []

    def get(url, params=None, headers=None, **_):
        if "/messages" in url:
            pedidos.append(params)
            antes = int(params.get("before") or 1 << 63)
            return Resposta([m for m in mensagens if int(m["id"]) < antes][:params["limit"]])
        if "/channels/" in url:
            return Resposta({"id": "1", "name": "geral", "type": 0})
        assert headers is None, "o token do bot não vai para o endereço do anexo"
        return Resposta(conteudo=b"abc") if "bom" in url else Resposta(status=404)

    monkeypatch.setattr(exportador.requests, "get", get)
    monkeypatch.setattr(exportador.time, "sleep", lambda _s: None)

    def exportar(**opcoes):
        ok, texto = exportador.exportar_canal("1", "token", pasta_destino=str(tmp_path), **opcoes)
        return ok, texto, json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8")) if ok else None

    return exportar, mensagens, pedidos, tmp_path


def dias(dados):
    return sorted({int(m["conteudo"].split("/")[0]) for m in dados["mensagens"]})


def testar_sem_periodo_exporta_tudo(canal):
    _, _, dados = canal[0]()
    assert dados["total_mensagens"] == 300 and dados["mensagens"][0]["conteudo"] == "1/0"


def testar_periodo_inclui_os_dois_dias_e_para_na_data_inicial(canal):
    exportar, _, pedidos, _ = canal
    ok, _, dados = exportar(de="08/12/2026", ate="2026-12-09")
    assert ok and dias(dados) == [8, 9] and dados["total_mensagens"] == 60
    assert dados["periodo"] == {"de": "2026-12-08", "ate": "2026-12-09"}
    assert len(pedidos) == 1, "não lê o canal inteiro"


def testar_so_uma_ponta_e_limite(canal):
    assert dias(canal[0](de="9/12/26")[2]) == [9, 10]


def testar_limite_dentro_do_periodo(canal):
    dados = canal[0](ate="02/12/2026", limite_mensagens=5)[2]
    assert dias(dados) == [2] and dados["total_mensagens"] == 5


@pytest.mark.parametrize("opcoes, trecho", [
    ({"de": "31/02/2026"}, "Data inválida"),
    ({"de": "05/12/2026", "ate": "01/12/2026"}, "vem depois"),
    ({"de": "01/01/2020", "ate": "02/01/2020"}, "Nenhuma mensagem"),
])
def testar_erros_em_texto(canal, opcoes, trecho):
    ok, texto, _ = canal[0](**opcoes)
    assert not ok and trecho in texto


def testar_anexos_numa_pasta_ao_lado(canal):
    exportar, mensagens, _, pasta = canal
    mensagens[0]["attachments"] = [
        {"filename": "../../fo to.png", "url": "https://cdn/bom", "size": 3},
        {"filename": "sumiu.png", "url": "https://cdn/ruim", "size": 3},
    ]
    ok, texto, dados = exportar(de="10/12/2026", baixar_anexos=True)
    bom, ruim = dados["mensagens"][-1]["anexos"]
    assert ok and "1 anexo(s) não baixaram" in texto and ruim["erro"] and "arquivo" not in ruim
    assert (pasta / bom["arquivo"]).read_bytes() == b"abc" and (pasta / bom["arquivo"]).resolve().parent.parent == pasta.resolve()
    assert len(list(pasta.glob("*_anexos/*"))) == 1


def testar_sem_a_opcao_nao_baixa(canal):
    exportar, mensagens, _, pasta = canal
    mensagens[0]["attachments"] = [{"filename": "a.png", "url": "https://cdn/bom", "size": 3}]
    exportar(de="10/12/2026")
    assert not list(pasta.glob("*_anexos"))

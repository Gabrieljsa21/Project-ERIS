import random

import pytest

from eris import db
from eris.core import stop


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "CAMINHO_BANCO", str(tmp_path / "eris.db"))
    monkeypatch.setattr(db, "PASTA_DADOS", str(tmp_path))
    db.inicializar()


def testar_normalizar_ignora_acento_maiuscula_e_espacos():
    assert stop.normalizar("  São   Paulo ") == "sao paulo"


def testar_baralho_passa_por_todas_as_letras_antes_de_repetir():
    stop._baralhos.clear()
    rng = random.Random(1)
    letras = [stop.sortear_letra("g1", rng=rng) for _ in range(len(stop.LETRAS))]
    assert sorted(letras) == sorted(stop.LETRAS)
    assert not set(letras) & set("KWXYQZ")
    total = len(stop.LETRAS + stop.LETRAS_DIFICEIS)
    dificeis = [stop.sortear_letra("g1", dificeis=True, rng=rng) for _ in range(total)]
    assert set("KWXYQZ") <= set(dificeis)


def testar_letra_nas_duas_formas_e_em_imagem():
    assert stop.mostrar_letra("I") == "I · i"
    assert stop.imagem_letra("I")[1:4] == b"PNG"


def testar_config_padrao_e_valores_invalidos(banco):
    assert stop.config(5) == stop.CONFIG_PADRAO
    db.salvar_config_stop(5, {"tempo": 90, "revisao": 7, "dificeis": True, "categorias": ["cor", "time", "x"]})
    cfg = stop.config(5)
    assert cfg["tempo"] == 90 and cfg["revisao"] == 60 and cfg["dificeis"] is True
    assert cfg["categorias"] == stop.CATEGORIAS_PADRAO  # menos de 5 válidas: volta ao padrão
    db.salvar_config_stop(5, {"categorias": ["cor", "time", "fruta", "nome", "animal"]})
    assert stop.config(5)["categorias"] == ["cor", "time", "fruta", "nome", "animal"]
    assert set(stop.sortear_categorias(stop.config(5)["categorias"])) == {"cor", "time", "fruta", "nome", "animal"}


def testar_sorteio_de_categorias_usa_os_ids_da_calliope():
    categorias = stop.sortear_categorias(rng=random.Random(2))
    assert len(categorias) == stop.CATEGORIAS_POR_RODADA == 5
    assert set(categorias) <= set(stop.CATEGORIAS)


def testar_correcao_sem_calliope():
    assert stop.corrigir("", "N", "animal") == (stop.VAZIA, "")
    assert stop.corrigir("gato", "N", "animal") == (stop.LETRA_ERRADA, "gato")
    assert stop.corrigir(" Ñandu ", "N", "animal") == (stop.OK, "Ñandu")


def testar_correcao_com_calliope():
    respostas = {
        "natal": {"valida": True, "motivo": "ok", "forma": "Natal"},
        "nhandeara": {"valida": False, "motivo": "desconhecida", "forma": "Nhandeara"},
    }
    validar = lambda palavra, letra, cat: respostas.get(palavra)
    assert stop.corrigir("natal", "N", "cep", validar) == (stop.OK, "Natal")
    assert stop.corrigir("nhandeara", "N", "cep", validar) == (stop.DUVIDA, "Nhandeara")
    # Falha da CALLIOPE no meio da rodada: vale a correção local.
    assert stop.corrigir("niteroi", "N", "cep", validar) == (stop.OK, "niteroi")


def testar_decisao_por_maioria_dos_outros_jogadores():
    jogadores = [1, 2, 3]
    assert stop.decidir(stop.OK, {}, 1, jogadores)
    assert stop.decidir(stop.OK, {2: False}, 1, jogadores)  # empate não derruba
    assert not stop.decidir(stop.OK, {2: False, 3: False}, 1, jogadores)
    assert not stop.decidir(stop.DUVIDA, {2: True}, 1, jogadores)
    assert stop.decidir(stop.DUVIDA, {2: True, 3: True}, 1, jogadores)
    # O voto do autor não conta: 2 recusas em 4 eleitores é empate.
    assert stop.decidir(stop.OK, {1: False, 2: False, 3: False}, 1, [1, 2, 3, 4, 5])
    assert stop.decidir(stop.DUVIDA, {}, 1, [1])  # sozinho, a dúvida vale
    assert not stop.decidir(stop.LETRA_ERRADA, {}, 1, jogadores)


def testar_pontos_unica_e_repetida():
    pontos = stop.pontuar({"animal": {1: "Naja", 2: "naja", 3: "Narval"}, "cor": {1: "Negro"}})
    assert pontos == {1: {"animal": 5, "cor": 10}, 2: {"animal": 5}, 3: {"animal": 10}}


def testar_ranking_semanal_soma_rodadas(banco):
    db.somar_pontos_stop(10, "2026-W49", {1: ("Ana", 30), 2: ("Bia", 15)})
    db.somar_pontos_stop(10, "2026-W49", {1: ("Ana", 10), 2: ("Bia", 40)})
    db.somar_pontos_stop(10, "2026-W50", {1: ("Ana", 99)})
    db.somar_pontos_stop(11, "2026-W49", {3: ("Caio", 99)})
    assert db.ranking_stop(10, "2026-W49") == [
        {"nome": "Bia", "pontos": 55, "rodadas": 2},
        {"nome": "Ana", "pontos": 40, "rodadas": 2},
    ]


def testar_semana_iso():
    import datetime
    instante = datetime.datetime(2026, 12, 4, 12).timestamp()
    assert stop.semana_atual(instante) == "2026-W49"


def testar_salvar_config_grava_so_o_que_vale(banco):
    cfg = stop.salvar_config(7, {"tempo": 180, "revisao": 999, "dificeis": 1, "categorias": ["cor", "nome", "time", "fruta", "animal", "zzz"]})
    assert cfg == {"tempo": 180, "revisao": 60, "dificeis": True, "categorias": ["cor", "nome", "time", "fruta", "animal"]}
    assert stop.config(7) == cfg
    opcoes = stop.opcoes_config()
    assert opcoes["categorias"]["cep"] == "CEP" and opcoes["minimo_categorias"] == 5


def testar_categorias_novas_ficam_fora_do_padrao(banco):
    novas = {"cantor", "ator", "adjetivo", "verbo", "esporte", "carro", "novela", "game", "personagem"}
    assert novas <= set(stop.CATEGORIAS) and not novas & set(stop.CONFIG_PADRAO["categorias"])
    cfg = stop.salvar_config(8, {"categorias": ["cantor", "ator", "adjetivo", "verbo", "game"]})
    assert cfg["categorias"] == ["cantor", "ator", "adjetivo", "verbo", "game"]
    assert len(stop.opcoes_config()["categorias"]) == 21  # cabe no menu do Discord (até 25)

import random

import pytest

from eris import db
from eris.core import quiz, stop


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "CAMINHO_BANCO", str(tmp_path / "eris.db"))
    monkeypatch.setattr(db, "PASTA_DADOS", str(tmp_path))
    db.inicializar()


def testar_base_curada_tem_quatro_alternativas_distintas_por_pergunta():
    base = quiz.base()
    assert set(base) == {"anime", "pokemon", "jogos"}
    for tema, itens in base.items():
        assert len(itens) >= 20, tema
        assert len({p for p, _c, _e in itens}) == len(itens), f"pergunta repetida em {tema}"
        for pergunta, certa, erradas in itens:
            assert len(erradas) == 3 and len({certa, *erradas}) == 4, pergunta
            assert all(len(o) <= 1024 for o in (certa, *erradas))


def testar_montar_embaralha_e_aponta_a_certa():
    montada = quiz.montar("P?", "certa", ["a", "b", "c"], "anime", random.Random(3))
    assert sorted(montada["opcoes"]) == ["a", "b", "c", "certa"]
    assert montada["opcoes"][montada["certa"]] == "certa"


def testar_sorteio_nao_repete_e_respeita_o_tema():
    perguntas = quiz.sortear_curadas(["pokemon"], 15, random.Random(1))
    assert len(perguntas) == 15 and {p["tema"] for p in perguntas} == {"pokemon"}
    assert len({p["pergunta"] for p in perguntas}) == 15
    assert len(quiz.sortear_curadas(["anime", "jogos"], 999)) == len(quiz.base()["anime"]) + len(quiz.base()["jogos"])


def testar_pontos_dez_por_acerto_e_bonus_para_o_mais_rapido():
    respostas = {3: 0, 2: 2, 1: 2}  # na ordem de chegada
    assert quiz.pontuar(2, respostas) == {2: 15, 1: 10}
    assert quiz.pontuar(1, respostas) == {}


def testar_pergunta_de_palavra_descarta_errada_que_tambem_vale():
    banco_palavras = {"fruta": ["Banana"], "cor": ["Bege"], "animal": ["Baleia"], "marca": ["Bic"],
                      "nome": ["Bruno"], "objeto": ["Bola"]}

    def exemplos(_letra, categoria, _n):
        return banco_palavras.get(categoria, [])

    def validar(palavra, _letra, categoria):
        vale = palavra in banco_palavras.get(categoria, []) or palavra == "Bege"  # "Bege" vale em tudo
        return {"motivo": "ok" if vale else "desconhecida"}

    rng = random.Random(4)
    rng.choice = lambda seq: "B" if seq == stop.LETRAS else seq[0]
    pergunta = quiz.pergunta_de_palavra(exemplos, validar, rng)
    assert pergunta is not None and pergunta["tema"] == "palavras"
    assert "com a letra B" in pergunta["pergunta"]
    assert "Bege" not in pergunta["opcoes"] or pergunta["opcoes"][pergunta["certa"]] == "Bege"
    assert len(set(pergunta["opcoes"])) == 4


def testar_toda_categoria_da_pergunta_existe_na_calliope():
    assert set(quiz.NA_PERGUNTA) <= set(stop.CATEGORIAS)


def testar_pergunta_de_palavra_sem_calliope_desiste():
    assert quiz.pergunta_de_palavra(lambda *a: None, lambda *a: None) is None


def testar_ranking_do_quiz_fica_separado_do_stop(banco):
    db.somar_pontos_quiz(1, "2026-W49", {10: ("Ana", 45)})
    db.somar_pontos_quiz(1, "2026-W49", {10: ("Ana", 20), 11: ("Bia", 30)})
    assert db.ranking_quiz(1, "2026-W49") == [{"nome": "Ana", "pontos": 65, "rodadas": 2},
                                             {"nome": "Bia", "pontos": 30, "rodadas": 1}]
    assert db.ranking_stop(1, "2026-W49") == []

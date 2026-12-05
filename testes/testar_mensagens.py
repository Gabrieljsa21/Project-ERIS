from eris.config import ANEXOS_MAX_BYTES_POR_MENSAGEM, ANEXOS_MAX_POR_MENSAGEM
from eris.core.mensagens import fatiar_mensagem, lotes_arquivos, nome_canal_valido


def testar_fatiar_curto_nao_corta():
    assert fatiar_mensagem("oi") == ["oi"]


def testar_fatiar_prefere_quebra_de_linha():
    texto = "a" * 15 + "\n" + "b" * 15
    assert fatiar_mensagem(texto, limite=20) == ["a" * 15, "b" * 15]


def testar_fatiar_sem_quebra_corta_no_limite():
    blocos = fatiar_mensagem("x" * 45, limite=20)
    assert [len(b) for b in blocos] == [20, 20, 5]


def testar_lotes_respeitam_quantidade():
    arquivos = [(f"{i}.txt", b"a") for i in range(ANEXOS_MAX_POR_MENSAGEM + 2)]
    lotes = lotes_arquivos(arquivos)
    assert [len(lote) for lote in lotes] == [ANEXOS_MAX_POR_MENSAGEM, 2]


def testar_lotes_respeitam_bytes_e_anexo_grande_vai_sozinho():
    grande = ("grande.bin", b"x" * (ANEXOS_MAX_BYTES_POR_MENSAGEM + 1))
    lotes = lotes_arquivos([("a.txt", b"a"), grande, ("b.txt", b"b")])
    assert [[nome for nome, _ in lote] for lote in lotes] == [["a.txt"], ["grande.bin"], ["b.txt"]]


def testar_nome_canal_valido():
    assert nome_canal_valido("  Notícias / Jogos!! ") == "notícias-jogos"
    assert nome_canal_valido("???") == "geral"


def testar_etiqueta_apaga_so_as_dela(monkeypatch):
    import asyncio

    from eris.core import mensagens

    class Mensagem:
        def __init__(self):
            self.apagada = False

        async def delete(self):
            self.apagada = True

    class Usuario:
        def __init__(self):
            self.enviadas = []

        async def send(self, *args, **kwargs):
            self.enviadas.append(Mensagem())
            return self.enviadas[-1]

    usuario = Usuario()

    class Cliente:
        async def fetch_user(self, _id):
            return usuario

    monkeypatch.setattr(mensagens, "_client_atual", Cliente())
    monkeypatch.setattr(mensagens, "_por_etiqueta", {})
    asyncio.run(mensagens.notificar_donos(["1"], "água", etiqueta="agua"))
    asyncio.run(mensagens.notificar_donos(["1"], "outra coisa"))
    assert asyncio.run(mensagens.apagar_etiqueta("agua")) == 1
    assert [m.apagada for m in usuario.enviadas] == [True, False]
    assert asyncio.run(mensagens.apagar_etiqueta("agua")) == 0

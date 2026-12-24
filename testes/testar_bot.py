"""Registro de comandos e papéis, sem conectar ao Discord."""
import asyncio
import importlib

import discord
import pytest
from discord import app_commands

from eris import bot


def _arvore():
    return app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))


def testar_papel_musica_sobe_sem_o_pandora_e_o_principal_nao(monkeypatch):
    def quebrado(nome):
        raise ImportError(f"{nome} indisponível")

    monkeypatch.setattr(bot.importlib, "import_module", quebrado)
    assert bot._carregar_pandora("musica") is None
    with pytest.raises(ImportError):
        bot._carregar_pandora("principal")


def testar_arvore_do_principal_monta_e_cabe_no_limite():
    arvore = _arvore()
    bot._registrar_slash_moderacao(arvore)
    bot._registrar_slash_exportar(arvore, "sem-token")
    bot._registrar_slash_voz(arvore)
    importlib.import_module("pandora.comandos").registrar(arvore)
    bot._registrar_slash_lista_desejo(arvore)
    bot._registrar_slash_stop(arvore)
    bot._registrar_slash_quiz(arvore)
    nomes = {c.name for c in arvore.get_commands()}
    assert {"moderacao", "mensagem", "canal", "cargo", "exportar", "conversar", "interprete", "tutora",
            "pandora", "wa", "pandora_admin", "stop", "quiz"} <= nomes
    for comando in arvore.get_commands():
        comando.to_dict(arvore)  # o corpo que o sync manda


def testar_moderacao_e_exportacao_recusam_quem_nao_e_dono(monkeypatch):
    monkeypatch.setattr(bot.seguranca, "eh_dono", lambda _id: False)
    arvore = _arvore()
    bot._registrar_slash_moderacao(arvore)
    bot._registrar_slash_exportar(arvore, "sem-token")
    comandos = [c for c in arvore.walk_commands() if isinstance(c, app_commands.Command)]
    assert len(comandos) > 10

    class Resposta:
        def __init__(self):
            self.avisos = []

        async def send_message(self, texto, ephemeral=False):
            self.avisos.append((texto, ephemeral))

    for comando in comandos:
        # Só `user` e `response`: tocar em servidor ou canal daria AttributeError.
        interacao = type("I", (), {})()
        interacao.user = type("U", (), {"id": 7})()
        interacao.response = Resposta()
        argumentos = {p.name: None for p in comando.parameters}
        asyncio.run(comando.callback(interacao, **argumentos))
        assert interacao.response.avisos == [("Esse comando é só pra dono da Galateia.", True)], comando.qualified_name

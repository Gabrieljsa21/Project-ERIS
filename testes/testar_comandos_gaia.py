import asyncio

from eris import bot
from eris.integrations import gaia_webhook


class _Arvore:
    def __init__(self):
        self.comandos, self.syncs = [], 0

    def add_command(self, comando):
        self.comandos.append(comando.name)

    async def sync(self):
        self.syncs += 1
        return self.comandos


_LISTA = {"sincronos": [{"nome": "abrir", "descricao": "Abre um app", "argumento": "app"}], "assincronos": []}


def testar_gaia_fora_do_ar_devolve_none(monkeypatch):
    monkeypatch.setattr(gaia_webhook, "_get", lambda rota: None)
    assert gaia_webhook.obter_comandos_gaia() is None


def testar_registra_quando_a_gaia_sobe(monkeypatch):
    respostas = [None, None, _LISTA]
    monkeypatch.setattr(gaia_webhook, "obter_comandos_gaia", lambda: respostas.pop(0))
    arvore = _Arvore()
    assert asyncio.run(bot._buscar_comandos_gaia_depois(arvore, intervalo=0, tentativas=5))
    assert arvore.comandos == ["abrir"]
    assert arvore.syncs == 1


def testar_desiste_depois_das_tentativas(monkeypatch):
    monkeypatch.setattr(gaia_webhook, "obter_comandos_gaia", lambda: None)
    arvore = _Arvore()
    assert not asyncio.run(bot._buscar_comandos_gaia_depois(arvore, intervalo=0, tentativas=3))
    assert arvore.syncs == 0

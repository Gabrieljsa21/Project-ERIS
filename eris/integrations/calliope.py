# -*- coding: utf-8 -*-
"""Cliente opcional da API de palavras da CALLIOPE (127.0.0.1:8805).

O ERIS funciona sem ela: o Stop em grupo sorteia sozinho e valida por voto.
Com a CALLIOPE no ar, ganha a correção pela base, os exemplos no fim da
rodada e o aprendizado das palavras aprovadas no voto. O ERIS nunca sobe a
CALLIOPE: desligada pelo usuário fica desligada.

Toda função é síncrona (chamar com `asyncio.to_thread`) e devolve None em
qualquer falha, para quem chama cair no modo sozinho."""
import json
import os
import urllib.parse
import urllib.request

URL_BASE = os.environ.get("CALLIOPE_URL", "http://127.0.0.1:8805")
TIMEOUT_SAUDE = 1
TIMEOUT = 5


def _get(rota, parametros=None, timeout=TIMEOUT):
    url = URL_BASE + rota
    if parametros:
        url += "?" + urllib.parse.urlencode(parametros)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resposta:
            return json.loads(resposta.read().decode("utf-8"))
    except Exception:
        return None


def disponivel():
    """True se a CALLIOPE responde e já tem a base importada."""
    dados = _get("/api/saude", timeout=TIMEOUT_SAUDE)
    return bool(dados and dados.get("ok"))


def validar(palavra, letra, categoria):
    """{"valida", "motivo" (ok/letra/desconhecida), "forma"} ou None."""
    return _get("/api/palavras/validar", {"palavra": palavra, "letra": letra, "categoria": categoria})


def exemplos(letra, categoria, qtd=3):
    dados = _get("/api/palavras/exemplos", {"letra": letra, "categoria": categoria, "qtd": qtd})
    return dados if isinstance(dados, list) else None


def aceitar(palavra, categoria):
    """Ensina à base uma palavra aprovada no voto do grupo."""
    corpo = json.dumps({"palavra": palavra, "categoria": categoria}).encode("utf-8")
    pedido = urllib.request.Request(URL_BASE + "/api/palavras/aceitar", data=corpo,
                                    headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT) as resposta:
            return bool(json.loads(resposta.read().decode("utf-8")).get("ok"))
    except Exception:
        return False

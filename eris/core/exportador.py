# -*- coding: utf-8 -*-
"""Exporta o histórico de um canal do Discord pra JSON - funcionalidade
equivalente ao DiscordChatExporter (github.com/Tyrrrz/DiscordChatExporter),
reimplementada em Python puro usando a API REST oficial do Discord direto
(mesmo padrão de `eris/core/mensagens.py::buscar_perfil_discord`) - não
precisa da conexão de Gateway (WebSocket) do bot pra isso, só o token já
basta pra ler mensagens de um canal. Extraído de
`integrations/discord/discord_exportador.py` (GAIA, antes da extração de
2026-08-24) - função administrativa do ERIS agora (ver docs/ARQUITETURA.md),
comportamento idêntico.

Exige que o bot já esteja no servidor de onde quer exportar, com permissão
de "Ver Canal" e "Ler Histórico de Mensagens" no canal específico."""
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta

import requests

from eris.config import PASTA_EXPORTACOES

API_BASE = "https://discord.com/api/v10"
LIMITE_POR_PAGINA = 100  # máximo permitido pela própria API por chamada
EPOCA_DISCORD_MS = 1420070400000  # 2015-01-01, início da contagem dos IDs

logger = logging.getLogger(__name__)


def interpretar_data(texto):
    """Dia escrito como 25/12/2026, 25/12/26 ou 2026-12-25, no fuso do PC. Vazio
    devolve None; o que não é data levanta ValueError."""
    texto = (texto or "").strip()
    if not texto:
        return None
    for formato in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato)
        except ValueError:
            pass
    raise ValueError(f"Data inválida: {texto[:20]}. Use dia/mês/ano.")


def _id_do_instante(momento):
    """Menor ID possível de uma mensagem enviada em `momento`: o ID do Discord
    começa pelo horário, então serve de filtro de data."""
    return max(0, int(momento.timestamp() * 1000) - EPOCA_DISCORD_MS) << 22


def _baixar_anexos(mensagens, pasta):
    """Baixa os anexos para `pasta` e anota em cada um o `arquivo` (relativo ao
    JSON) ou o `erro`. Um que falha não para os outros. Devolve quantos falharam."""
    falhas = 0
    for msg in mensagens:
        for indice, anexo in enumerate(msg["anexos"]):
            nome = re.sub(r"[^\w.-]", "_", anexo["nome"] or "anexo")[-80:]
            destino = os.path.join(pasta, f"{msg['id']}_{indice}_{nome}")
            try:
                with requests.get(anexo["url"], stream=True, timeout=60) as resp:
                    resp.raise_for_status()
                    os.makedirs(pasta, exist_ok=True)
                    with open(destino, "wb") as f:
                        for bloco in resp.iter_content(1 << 16):
                            f.write(bloco)
                anexo["arquivo"] = f"{os.path.basename(pasta)}/{os.path.basename(destino)}"
            except Exception as e:
                falhas += 1
                anexo["erro"] = type(e).__name__
                logger.warning("Anexo da mensagem %s não baixou: %s", msg["id"], type(e).__name__)
                if os.path.exists(destino):
                    os.remove(destino)  # download pela metade
    return falhas


def _headers(token):
    return {"Authorization": f"Bot {token}"}


def _autor_para_dict(autor):
    return {
        "id": autor.get("id"),
        "username": autor.get("username"),
        "nome_exibicao": autor.get("global_name") or autor.get("username"),
        "bot": autor.get("bot", False),
    }


def _mensagem_para_dict(msg):
    return {
        "id": msg.get("id"),
        "timestamp": msg.get("timestamp"),
        "timestamp_editado": msg.get("edited_timestamp"),
        "autor": _autor_para_dict(msg.get("author", {})),
        "conteudo": msg.get("content", ""),
        "anexos": [
            {"nome": a.get("filename"), "url": a.get("url"), "tamanho_bytes": a.get("size")}
            for a in msg.get("attachments", [])
        ],
        "embeds": [
            {"titulo": e.get("title"), "descricao": e.get("description"), "url": e.get("url")}
            for e in msg.get("embeds", [])
        ],
        "reacoes": [
            {"emoji": (r.get("emoji") or {}).get("name"), "quantidade": r.get("count")}
            for r in msg.get("reactions", [])
        ],
    }


def obter_info_canal(channel_id, token):
    """Devolve (ok, dados_ou_erro) - usado tanto pela exportação em si quanto
    pra validar rapidamente um ID de canal antes de disparar a exportação
    completa (que pode demorar em canais grandes)."""
    try:
        resp = requests.get(f"{API_BASE}/channels/{channel_id}", headers=_headers(token), timeout=15)
    except Exception as e:
        return False, f"Erro ao consultar o canal: {e}"
    if resp.status_code != 200:
        return False, (
            f"Não consegui acessar o canal (status {resp.status_code}) - confirme que "
            f"o bot está nesse servidor com permissão de ver o canal e ler o "
            f"histórico. Resposta: {resp.text[:200]}"
        )
    return True, resp.json()


def exportar_canal(channel_id, token, limite_mensagens=None, pasta_destino=PASTA_EXPORTACOES,
                   de=None, ate=None, baixar_anexos=False):
    """Exporta o histórico de um canal pra um arquivo JSON. `limite_mensagens`:
    None = exporta tudo (pode demorar em canais grandes, por causa do rate
    limit da própria API); um número = para depois de coletar essa
    quantidade (as mais recentes). `de` e `ate`: primeiro e último dia, os dois
    incluídos (`interpretar_data`). `baixar_anexos`: grava os arquivos numa pasta
    ao lado do JSON. Devolve (ok: bool, texto para mostrar: str) - nunca levanta
    exceção."""
    if not token:
        return False, "DISCORD_BOT_TOKEN não configurado."
    try:
        inicio, fim = interpretar_data(de), interpretar_data(ate)
    except ValueError as e:
        return False, str(e)
    if inicio and fim and inicio > fim:
        return False, "A data inicial vem depois da final."
    primeiro_id = _id_do_instante(inicio) if inicio else 0

    ok, info_canal = obter_info_canal(channel_id, token)
    if not ok:
        return False, info_canal

    mensagens = []
    before = _id_do_instante(fim + timedelta(days=1)) if fim else None
    try:
        while True:
            params = {"limit": LIMITE_POR_PAGINA}
            if before:
                params["before"] = before
            resp = requests.get(f"{API_BASE}/channels/{channel_id}/messages", headers=_headers(token), params=params, timeout=15)

            if resp.status_code == 429:
                espera = resp.json().get("retry_after", 2)
                time.sleep(espera + 0.5)
                continue
            if resp.status_code != 200:
                return False, f"Erro ao buscar mensagens (status {resp.status_code}): {resp.text[:200]}"

            pagina = resp.json()
            if not pagina:
                break
            no_periodo = [m for m in pagina if int(m["id"]) >= primeiro_id]
            mensagens.extend(no_periodo)
            before = pagina[-1]["id"]
            if limite_mensagens and len(mensagens) >= limite_mensagens:
                mensagens = mensagens[:limite_mensagens]
                break
            if len(no_periodo) < len(pagina):  # passou da data inicial
                break
            time.sleep(0.5)  # margem extra além do rate limit
    except Exception as e:
        return False, f"Erro durante a exportação: {e}"

    if not mensagens and (inicio or fim):
        return False, "Nenhuma mensagem nesse período."
    mensagens_ordenadas = [_mensagem_para_dict(m) for m in reversed(mensagens)]

    dados_exportados = {
        "canal": {"id": info_canal.get("id"), "nome": info_canal.get("name"), "tipo": info_canal.get("type")},
        "total_mensagens": len(mensagens_ordenadas),
        "exportado_em": datetime.now().isoformat(),
        "periodo": {"de": inicio and f"{inicio:%Y-%m-%d}", "ate": fim and f"{fim:%Y-%m-%d}"},
        "mensagens": mensagens_ordenadas,
    }

    os.makedirs(pasta_destino, exist_ok=True)
    nome_canal_seguro = "".join(c for c in (info_canal.get("name") or str(channel_id)) if c.isalnum() or c in "-_")
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
    nome_arquivo = f"discord_{nome_canal_seguro}_{carimbo}.json"
    caminho = os.path.join(pasta_destino, nome_arquivo)
    falhas = _baixar_anexos(mensagens_ordenadas, caminho.removesuffix(".json") + "_anexos") if baixar_anexos else 0

    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados_exportados, f, ensure_ascii=False, indent=2)

    return True, caminho + (f" ({falhas} anexo(s) não baixaram)" if falhas else "")

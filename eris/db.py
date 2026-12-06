# -*- coding: utf-8 -*-
"""Persistência do NÚCLEO do ERIS via SQLite (`sqlite3` da stdlib, sem
dependência nova) - donos, roteamento (quem recebe resposta de persona),
cache de servidores e auditoria de moderação.

🔥 O Colecionador (14 tabelas `colecao_*`) foi EXTRAÍDO pro Project-PANDORA
em 2026-08-29 (biblioteca Python local, `pandora.db` - banco PRÓPRIO,
`data/pandora.db`, não mais `data/eris.db`) - ver "Extraído pro Project
PANDORA" em `docs/ARQUITETURA.md`. Esse era o motivo original da escolha de
SQLite aqui (mencionado no commit original: "domínios futuros de alta
cardinalidade... colecionáveis") - hoje esse domínio já cresceu e saiu
daqui, mas SQLite continua sendo a escolha certa pro núcleo (donos/
roteamento/auditoria também têm formato relacional, não кv solto)."""
import json
import os
import sqlite3
from contextlib import contextmanager

from eris.config import CAMINHO_BANCO, PASTA_DADOS

_SCHEMA = """
CREATE TABLE IF NOT EXISTS donos (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS config_roteamento (
    chave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE IF NOT EXISTS guilds_desativados (
    guild_id TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS guilds_cache (
    guild_id TEXT PRIMARY KEY,
    nome TEXT
);

CREATE TABLE IF NOT EXISTS auditoria_moderacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    ator_id TEXT NOT NULL,
    acao TEXT NOT NULL,
    alvo TEXT,
    guild_id TEXT,
    detalhe TEXT
);

CREATE TABLE IF NOT EXISTS stop_pontos (
    guild_id TEXT NOT NULL,
    semana TEXT NOT NULL,
    usuario_id TEXT NOT NULL,
    nome TEXT NOT NULL,
    pontos INTEGER NOT NULL DEFAULT 0,
    rodadas INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (guild_id, semana, usuario_id)
);

CREATE TABLE IF NOT EXISTS quiz_pontos (
    guild_id TEXT NOT NULL,
    semana TEXT NOT NULL,
    usuario_id TEXT NOT NULL,
    nome TEXT NOT NULL,
    pontos INTEGER NOT NULL DEFAULT 0,
    rodadas INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (guild_id, semana, usuario_id)
);

CREATE TABLE IF NOT EXISTS stop_config (
    guild_id TEXT PRIMARY KEY,
    dados TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stop_anuncio (
    guild_id TEXT PRIMARY KEY,
    canal_id TEXT NOT NULL,
    semana_anunciada TEXT NOT NULL
);
"""

# 🔥 Valores padrão de config_roteamento (2026-08-24) - mesmo default de sempre
# (`obter_config_servidor_discord`, GAIA, antes da extração): sem servidor
# configurado, só responde em DM; discord_active precisa ser ligado
# explicitamente no Painel (nunca liga sozinho).
_PADROES_CONFIG = {
    "discord_active": "0",
    "server_active": "0",
    "mentions": "1",
    "target_user_active": "0",
    "target_user_name": "",
}


# 🔥 Cache em memória (2026-11-12) - `eh_dono` e `deve_processar_mensagem`
# rodam a cada mensagem de qualquer servidor e abriam até 3 conexões SQLite
# cada vez. Toda escrita passa por este módulo (Painel da GAIA via
# `api_bridge.py`, mesmo processo), então basta esvaziar o cache nas funções
# de gravação abaixo.
_cache = {}


def _invalidar_cache():
    _cache.clear()


def _garantir_pasta():
    os.makedirs(PASTA_DADOS, exist_ok=True)


@contextmanager
def conexao():
    _garantir_pasta()
    conn = sqlite3.connect(CAMINHO_BANCO)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def inicializar():
    with conexao() as conn:
        conn.executescript(_SCHEMA)
        for chave, valor in _PADROES_CONFIG.items():
            conn.execute(
                "INSERT OR IGNORE INTO config_roteamento (chave, valor) VALUES (?, ?)",
                (chave, valor),
            )


# --------------------------------------------------------------------------
# Donos
# --------------------------------------------------------------------------

def listar_donos():
    with conexao() as conn:
        linhas = conn.execute("SELECT id, nome, ativo FROM donos ORDER BY nome").fetchall()
        return [{"id": r["id"], "nome": r["nome"], "ativo": bool(r["ativo"])} for r in linhas]


def ids_donos_ativos():
    if "donos_ativos" not in _cache:
        with conexao() as conn:
            linhas = conn.execute("SELECT id FROM donos WHERE ativo = 1").fetchall()
        _cache["donos_ativos"] = frozenset(r["id"] for r in linhas)
    return _cache["donos_ativos"]


def salvar_donos(lista):
    """Substitui a lista inteira (mesmo contrato que `salvar_discord_donos`
    tinha na GAIA) - `lista`: [{"id", "nome", "ativo"}, ...]."""
    _invalidar_cache()
    with conexao() as conn:
        conn.execute("DELETE FROM donos")
        conn.executemany(
            "INSERT INTO donos (id, nome, ativo) VALUES (?, ?, ?)",
            [(str(d["id"]), d["nome"], 1 if d.get("ativo") else 0) for d in lista],
        )


def importar_donos_bootstrap(ids):
    """Só popula se a tabela estiver vazia (primeira execução) - mesma ideia
    da migração automática que existia em `obter_discord_donos` (GAIA):
    importa `DISCORD_OWNER_IDS` do `.env` uma vez, sem sobrescrever o que já
    foi configurado depois pelo Painel."""
    if listar_donos():
        return
    if not ids:
        return
    salvar_donos([{"id": i, "nome": f"Conta {n + 1} (bootstrap do .env)", "ativo": True} for n, i in enumerate(ids)])


# --------------------------------------------------------------------------
# Roteamento (filtro de "vale a pena chamar a persona?")
# --------------------------------------------------------------------------

def obter_config_roteamento():
    if "roteamento" not in _cache:
        _cache["roteamento"] = _ler_config_roteamento()
    return dict(_cache["roteamento"], disabled_guilds=list(_cache["roteamento"]["disabled_guilds"]))


def _ler_config_roteamento():
    with conexao() as conn:
        linhas = conn.execute("SELECT chave, valor FROM config_roteamento").fetchall()
        cfg = {r["chave"]: r["valor"] for r in linhas}
    desativados = listar_guilds_desativados()
    return {
        "discord_active": cfg.get("discord_active", "0") == "1",
        "server_active": cfg.get("server_active", "0") == "1",
        "mentions": cfg.get("mentions", "1") == "1",
        "target_user_active": cfg.get("target_user_active", "0") == "1",
        "target_user_name": cfg.get("target_user_name", ""),
        "disabled_guilds": desativados,
    }


def salvar_config_roteamento(campo, valor):
    """`campo` em {"discord_active", "server_active", "mentions",
    "target_user_active", "target_user_name"} - `disabled_guilds` tem sua
    própria função (ver `definir_guild_desativado`) por ser uma lista, não um
    valor escalar."""
    valor_serializado = "1" if valor is True else "0" if valor is False else str(valor)
    _invalidar_cache()
    with conexao() as conn:
        conn.execute(
            "INSERT INTO config_roteamento (chave, valor) VALUES (?, ?) "
            "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
            (campo, valor_serializado),
        )


def listar_guilds_desativados():
    with conexao() as conn:
        linhas = conn.execute("SELECT guild_id FROM guilds_desativados").fetchall()
        return [r["guild_id"] for r in linhas]


def definir_guild_desativado(guild_id, desativado):
    _invalidar_cache()
    with conexao() as conn:
        if desativado:
            conn.execute("INSERT OR IGNORE INTO guilds_desativados (guild_id) VALUES (?)", (str(guild_id),))
        else:
            conn.execute("DELETE FROM guilds_desativados WHERE guild_id = ?", (str(guild_id),))


# --------------------------------------------------------------------------
# Cache de servidores (só exibição no Painel da GAIA)
# --------------------------------------------------------------------------

def salvar_guilds_cache(guilds):
    """`guilds`: [{"id", "name"}, ...] - substitui a lista inteira, chamado
    em on_ready/on_guild_join (ver eris/bot.py)."""
    with conexao() as conn:
        conn.execute("DELETE FROM guilds_cache")
        conn.executemany(
            "INSERT INTO guilds_cache (guild_id, nome) VALUES (?, ?)",
            [(str(g["id"]), g["name"]) for g in guilds],
        )


def obter_guilds_cache():
    with conexao() as conn:
        linhas = conn.execute("SELECT guild_id, nome FROM guilds_cache ORDER BY nome").fetchall()
        return [{"id": r["guild_id"], "name": r["nome"]} for r in linhas]


# --------------------------------------------------------------------------
# Auditoria de moderação
# --------------------------------------------------------------------------

def registrar_auditoria(timestamp, ator_id, acao, alvo=None, guild_id=None, detalhe=None):
    with conexao() as conn:
        conn.execute(
            "INSERT INTO auditoria_moderacao (timestamp, ator_id, acao, alvo, guild_id, detalhe) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (timestamp, str(ator_id), acao, alvo, str(guild_id) if guild_id else None, detalhe),
        )


def listar_auditoria(limite=50):
    with conexao() as conn:
        linhas = conn.execute(
            "SELECT timestamp, ator_id, acao, alvo, guild_id, detalhe FROM auditoria_moderacao "
            "ORDER BY id DESC LIMIT ?",
            (limite,),
        ).fetchall()
        return [dict(r) for r in linhas]



# --------------------------------------------------------------------------
# Ranking semanal do Stop em grupo (eris/core/stop.py)
# --------------------------------------------------------------------------

_TABELAS_PONTOS = {"stop": "stop_pontos", "quiz": "quiz_pontos"}  # o nome da tabela não vem de fora


def _somar_pontos(jogo, guild_id, semana, totais):
    """`totais`: {jogador_id: (nome, pontos)} de uma rodada (Stop) ou de um
    quiz inteiro; soma no ranking da semana e conta mais uma para cada jogador."""
    with conexao() as conn:
        conn.executemany(
            f"INSERT INTO {_TABELAS_PONTOS[jogo]} (guild_id, semana, usuario_id, nome, pontos, rodadas) "
            "VALUES (?, ?, ?, ?, ?, 1) "
            "ON CONFLICT (guild_id, semana, usuario_id) DO UPDATE SET "
            "nome = excluded.nome, pontos = pontos + excluded.pontos, rodadas = rodadas + 1",
            [(str(guild_id), semana, str(j), nome, pontos) for j, (nome, pontos) in totais.items()],
        )


def _ranking(jogo, guild_id, semana, limite):
    with conexao() as conn:
        linhas = conn.execute(
            f"SELECT nome, pontos, rodadas FROM {_TABELAS_PONTOS[jogo]} WHERE guild_id = ? AND semana = ? "
            "ORDER BY pontos DESC, rodadas ASC LIMIT ?",
            (str(guild_id), semana, limite),
        ).fetchall()
        return [dict(r) for r in linhas]


def somar_pontos_stop(guild_id, semana, totais):
    _somar_pontos("stop", guild_id, semana, totais)


def ranking_stop(guild_id, semana, limite=10):
    return _ranking("stop", guild_id, semana, limite)


def somar_pontos_quiz(guild_id, semana, totais):
    _somar_pontos("quiz", guild_id, semana, totais)


def ranking_quiz(guild_id, semana, limite=10):
    return _ranking("quiz", guild_id, semana, limite)


def registrar_canal_stop(guild_id, canal_id, semana_anterior):
    """Guarda o último canal onde o servidor jogou, para o campeão da semana
    sair ali. Na primeira vez marca a semana anterior como já anunciada."""
    with conexao() as conn:
        conn.execute(
            "INSERT INTO stop_anuncio (guild_id, canal_id, semana_anunciada) VALUES (?, ?, ?) "
            "ON CONFLICT (guild_id) DO UPDATE SET canal_id = excluded.canal_id",
            (str(guild_id), str(canal_id), semana_anterior),
        )


def anuncios_stop_pendentes(semana):
    """[(guild_id, canal_id)] dos servidores que ainda não viram o campeão de `semana`."""
    with conexao() as conn:
        linhas = conn.execute(
            "SELECT guild_id, canal_id FROM stop_anuncio WHERE semana_anunciada < ?", (semana,)
        ).fetchall()
    return [(l["guild_id"], l["canal_id"]) for l in linhas]


def marcar_anuncio_stop(guild_id, semana):
    with conexao() as conn:
        conn.execute("UPDATE stop_anuncio SET semana_anunciada = ? WHERE guild_id = ?", (semana, str(guild_id)))


def obter_config_stop(guild_id):
    """Configuração do Stop do servidor como foi salva ({} se nunca salva);
    os padrões e a validação ficam em `eris/core/stop.py::config`."""
    with conexao() as conn:
        linha = conn.execute("SELECT dados FROM stop_config WHERE guild_id = ?", (str(guild_id),)).fetchone()
    try:
        return json.loads(linha["dados"]) if linha else {}
    except ValueError:
        return {}


def salvar_config_stop(guild_id, cfg):
    with conexao() as conn:
        conn.execute(
            "INSERT INTO stop_config (guild_id, dados) VALUES (?, ?) "
            "ON CONFLICT (guild_id) DO UPDATE SET dados = excluded.dados",
            (str(guild_id), json.dumps(cfg, ensure_ascii=False)),
        )

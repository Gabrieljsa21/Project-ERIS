# -*- coding: utf-8 -*-
"""Constantes compartilhadas do ERIS - extraído da GAIA em 2026-08-24 (ver
`Project G.A.I.A/assistant/docs/ECOSSISTEMA_PROJETOS.md` -> "Project ERIS").

Fronteira do projeto: o ERIS executa tudo que exige conhecer a API/permissões/
funcionamento interno do Discord (conexão, segurança, mensagens, moderação,
exportação, voz como TRANSPORTE) - ele nunca decide conteúdo. Toda decisão de
persona (o que responder, se vale falar algo) continua na GAIA, consultada
por um webhook reverso (`eris/integrations/gaia_webhook.py`) só para as
mensagens que passam pelo filtro local de roteamento (ver
`eris/core/seguranca.py`)."""
import os

PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_DADOS = os.path.join(PASTA_PROJETO, "data")
CAMINHO_BANCO = os.path.join(PASTA_DADOS, "eris.db")
PASTA_EXPORTACOES = os.path.join(PASTA_DADOS, "exportacoes_discord")
# Logs fora do repositório (padrão do ecossistema): um AAAA-MM-DD.log por dia,
# mais crash_<papel>.log e watchdog_<papel>.log.
PASTA_LOGS = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local"),
    "Ecossistema", "ERIS", "Logs",
)

PORTA_API_ERIS = 8772
# 🔥 Porta dummy só pra travar instância única (mesmo truque do HESTIA/MOIRAI) -
# checada ANTES de conectar no gateway do Discord, pra uma 2ª instância nem
# chegar a autenticar o MESMO token duas vezes.
PORTA_INSTANCIA_UNICA = 8773

# 🔥 Trava de instância única SEPARADA pro papel "musica" (2ª instância do
# ERIS, bot Discord PRÓPRIO - ver `eris/main.py`/`.env.musica.example`) - tem
# que ser outra porta, senão a 2ª instância se acha duplicada da 1ª e recusa
# subir. Essa instância não abre `PORTA_API_ERIS` (não precisa que a GAIA
# chame NELA - só ela chamando a GAIA via `gaia_webhook`).
PORTA_INSTANCIA_UNICA_MUSICA = 8779

# 🔥 Porta de controle remoto do papel "musica" (2026-08-30, pedido do
# usuário: "falei q era p criar apenas 1 [icone]... o bot de musica ficava
# caindo direto" - só o papel "principal" mostra ícone de bandeja agora, ver
# `eris/tray.py`) - "musica" escuta aqui por comandos texto simples
# (FECHAR/REINICIAR) mandados pelo tray do "principal", já que os 2 continuam
# processos separados (crash de um não derruba o outro - histórico real de
# instabilidade do papel música durante a extração do Colecionador pro
# Project PANDORA).
PORTA_CONTROLE_MUSICA = 8780

# 🔥 Base do webhook reverso (ERIS -> GAIA) - mesma porta do servidor
# `integrations/iris_bridge.py` que já atende MOIRAI/HESTIA/IRIS (8766), só
# com rotas novas (`/eris/mensagem`, `/eris/comando`). Ajustável via .env pra
# quem roda a GAIA noutra máquina/porta.
URL_BASE_GAIA = os.environ.get("GAIA_WEBHOOK_URL", "http://127.0.0.1:8766")

LIMITE_CARACTERES_MENSAGEM = 2000
ANEXOS_MAX_POR_MENSAGEM = 5
ANEXOS_MAX_BYTES_POR_MENSAGEM = 8 * 1024 * 1024

RATE_LIMIT_JANELA_SEGUNDOS = 60
RATE_LIMIT_MAX_MENSAGENS = 15

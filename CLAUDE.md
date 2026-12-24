# Project ERIS

Bot de Discord do ecossistema, com API local em `127.0.0.1:8772` (só no papel principal). Roda em duas instâncias: `principal` (moderação, DMs, voz, Stop, Colecionador do PANDORA) e `musica` (bot próprio, só `/musica` e `/caos`). Quem consome a API é a GAIA, que decide o conteúdo das respostas. O ERIS executa e nunca decide o que dizer.

## Ao mudar o código

- Contrato HTTP (rota, campo, formato) ou webhook reverso (`eris/integrations/gaia_webhook.py`) mudou: a PR da GAIA que acompanha sobe junto e os processos são reiniciados juntos.
- Comandos de ação da GAIA (`/abrir`, `/jornalista` etc.) não são escritos aqui: o ERIS busca a lista em `GET /eris/comandos` da GAIA no boot (se ela ainda não subiu, tenta de novo por até 10 min). Comando novo do lado da GAIA só aparece depois de reiniciar o ERIS.
- Moderação e exportação só aceitam donos (`seguranca.eh_dono`, tabela `donos` do `data/eris.db`), nunca cargo de administrador. `/musica_admin` e `/pandora_admin` usam permissão de administrador do servidor.
- Os papéis `principal` e `musica` são processos separados de propósito (uma queda não derruba a outra). Comando novo precisa decidir em qual papel registra, em `iniciar_bot` de `eris/bot.py`.
- O PANDORA é importado em tempo de execução (`_carregar_pandora`): no papel `principal` ele é obrigatório, no `musica` só o auto-colecionador.
- Dados em `data/` (`eris.db`, JSONs, exportações) ficam fora do git. Token só no `.env` e no `.env.musica`, nunca em log: toda saída passa por `eris/seguranca_log.py`.
- Log em `%LOCALAPPDATA%\Ecossistema\ERIS\Logs\` (`PASTA_LOGS` em `eris/config.py`): `AAAA-MM-DD.log` gravado pelo componente `log` (`eris/registro.py`, cópia de `Project-GAIA/componentes`, nunca editada aqui) com 30 dias de retenção, `crash_<papel>.log` e `watchdog_<papel>.log` (gravado pelo próprio watchdog; nada pode redirecionar saída para ele, ou o arquivo trava). Antes de perguntar ao usuário o que aconteceu, ler o log.
- Testes: `.venv\Scripts\python.exe -m pytest` (pasta `testes/`, arquivos `testar_*.py`).

## Ao subir para o git

Cada PR leva, no mesmo commit:

- versão nova em `pyproject.toml` (e `uv.lock` do pacote) e entrada no `CHANGELOG.md` sob `## [X.Y.Z] - AAAA-MM-DD`; tag `vX.Y.Z` no commit mesclado;
- `docs/ARQUITETURA.md` quando a decisão técnica mudar;
- `docs/FUNCIONALIDADES.md` quando mudar um comando, botão ou aviso;
- `docs/TODO.md` só com pendências: item feito sai do arquivo.

Padrão completo: `../Project-GAIA/docs/PADRAO_PROJETOS.md`.

## Reiniciar depois de mesclar

Python não recarrega código. Fechar as duas instâncias pelo menu da bandeja da GAIA (ou pelo ícone, ou `encerrar_eris.ps1` se o ícone não responder) e abrir de novo com `iniciar_eris_oculto.vbs`. Conferir no log que as duas instâncias conectaram ("Bot conectado como ...").

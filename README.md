<p align="center">
  <img src="assets/icone_eris.png" alt="Project ERIS" width="180">
</p>

# Project ERIS

Bot de Discord que cuida da conexão, segurança, moderação, mensagens, exportação de canais e voz.

## Recursos principais

- comandos de moderação e controle de cargos e canais;
- mensagens diretas, menções e respostas em canais permitidos;
- aprovação por DM das respostas de WhatsApp sugeridas pelo THOTH, e as perguntas de confirmação do cofre dele;
- exportação de canais para JSON;
- modos de conversa por voz;
- Quiz em grupo de anime, Pokémon, jogos e palavras (`/quiz`), com ranking semanal;
- Stop (adedanha) em grupo, com partidas de várias rodadas, placar, ranking e campeão da semana, e configurações por servidor (`/stop config`, com categorias próprias);
- reprodução musical em uma instância separada;
- ícone na bandeja e reinício automático após falhas.

## Origem do nome

ERIS vem de Éris (Ἔρις), deusa grega da discórdia, da rivalidade e da contenda. O próprio nome grego está ligado a disputa e conflito. A ligação com o Discord é direta: **Éris → discórdia → Discord**.

No mito, Éris usa a Maçã Dourada para provocar a disputa que leva ao Julgamento de Páris. Por isso, a maçã dourada virou o símbolo do projeto.

### Identidade visual

A logo mostra uma maçã dourada fragmentada, com um núcleo escuro atravessado por energia azul. A maçã remete à Maçã da Discórdia, enquanto os fragmentos sugerem instabilidade e efeitos que se espalham.

A energia azul leva o símbolo mitológico para a paleta tecnológica do ecossistema. A composição reúne **maçã → fragmentação → discórdia → Discord**.

## Requisitos

- Python 3.11 ou mais recente;
- bot criado no Discord;
- token do bot no arquivo `.env`.

## Instalação e uso

```powershell
uv venv
uv pip install -e .
Copy-Item .env.example .env
python -m eris.main
```

Preencha `DISCORD_BOT_TOKEN` no `.env`. `DISCORD_OWNER_IDS` define os donos na primeira execução. Depois disso, a lista fica salva em `data/eris.db`.

Em uso diário, `iniciar_eris_oculto.vbs` abre as instâncias principal e de música sem terminais visíveis. O ícone da bandeja permite ver logs, reiniciar e encerrar as duas instâncias. Quando a ERIS é ligada pela GAIA (menu da bandeja dela), esse ícone não aparece: o controle fica no menu da GAIA. Use `encerrar_eris.ps1` somente quando o ícone não responder.

## Testes

```
uv sync --group dev
.venv\Scripts\python.exe -m pytest
```

## Integrações com outros projetos

- **GAIA:** cria o conteúdo das conversas, interpreta voz e envia mensagens programadas. Se estiver desligada, os recursos locais do bot continuam ativos.
- **ECHO:** escolhe músicas com base no gosto de cada pessoa e evita repetições durante a sessão.
- **CALLIOPE:** quando está no ar, corrige as respostas do Stop pela base de palavras dela. Sem ela, o Stop valida por voto do grupo.
- **PANDORA:** acrescenta o colecionador de personagens, incluindo rolls, claims, afinidade, loja, party, batalhas e eventos.

## Logs

Os logs ficam em `%LOCALAPPDATA%\Ecossistema\ERIS\Logs\`. O ERIS grava um arquivo por dia, `AAAA-MM-DD.log`, com 30 dias de retenção e nível em cada linha (`INFO`, `WARNING`, `ERROR`). As duas instâncias escrevem no mesmo arquivo. Os supervisores gravam `watchdog_principal.log` e `watchdog_musica.log` (quem encerrou o bot e quando ele voltou), e quedas graves vão para `crash_<papel>.log`. "Ver logs" na bandeja abre essa pasta.

## Documentação

- [Funcionalidades](docs/FUNCIONALIDADES.md)
- [Arquitetura](docs/ARQUITETURA.md)
- [Pendências](docs/TODO.md)
- [Histórico de versões](CHANGELOG.md)
- [Instruções para o Claude](CLAUDE.md)
- [Padrão dos projetos do ecossistema](../Project-GAIA/docs/PADRAO_PROJETOS.md)

## Situação atual

O bot principal e o bot de música rodam em processos separados. Moderação, mensagens, exportação, voz e a ponte local estão em uso.

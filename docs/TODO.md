# TODO - Project ERIS

Só pendências. Item concluído sai daqui e vai para o `CHANGELOG.md` (e para o `ARQUITETURA.md`, se for decisão técnica).

## Pendências

### Roteiro de validação ao vivo

**Prioridade:** Alta | **Complexidade:** Baixa (depende de você no Discord)

Só a voz do Modo Conversa foi validada num servidor de verdade (2026-08-25).
O resto passou só pela suíte local. Marque o que conferir e tire do arquivo.

Texto e moderação (papel "principal"):
- [ ] conversa por DM de ponta a ponta com a GAIA;
- [ ] um comando de cada grupo: `/moderacao`, `/mensagem`, `/canal`, `/cargo`;
- [ ] `/exportar` de um canal;
- [ ] `/jornalista` demorado (timeout de 90 s);
- [ ] comandos da GAIA (`/abrir` etc.) presentes depois de ligar o ERIS antes da GAIA (0.13.2: entram sozinhos até 10 min depois).

Jogos:
- [ ] `/stop jogar rodadas:3`, botão "Próxima rodada" e `/stop config` com categoria própria;
- [ ] `/quiz jogar` com dois jogadores e o tema Palavras (CALLIOPE ligada) e sem ela;
- [ ] partida de Stop com a CALLIOPE desligada (correção só por voto).

THOTH (DM com botões):
- [ ] Enviar, Editar e Descartar numa DM de aprovação;
- [ ] clicar depois de reiniciar o papel "principal" (botões persistentes, "Editar" preenchido);
- [ ] envio pelo WhatsApp perto dos 60 s (timeout de 120 s do lado do ERIS);
- [ ] DM longa dividida em duas mensagens: status e botões desabilitados.

Colecionador e voz:
- [ ] `/pandora`, `/wa` e `/pandora_admin`;
- [ ] Intérprete e Tutora por voz numa call.

Papel "musica" (hoje desligado por escolha sua; vale quando for usá-lo):
- [ ] 👍, ▶️ e 📋 num "Tocando agora" depois de reiniciar o papel;
- [ ] o papel subindo com o PANDORA indisponível.

### Causa dos reinícios do papel "principal"

**Prioridade:** Média | **Complexidade:** Média

Em 2026-12-07 o processo do bot foi religado 10 vezes, com o watchdog de pé
desde 02/12. A saída do watchdog ia para o nada quando a GAIA o liga, então a
causa não ficou registrada. Desde a 0.13.2 ele grava `watchdog_principal.log`
sozinho: depois de alguns dias, ler os códigos de saída e investigar.

### Mover `eris/comandos_pandora.py` para o PANDORA

**Prioridade:** Média | **Complexidade:** Média

O ERIS ainda registra os comandos do Colecionador (agora num módulo
próprio, fora do `bot.py`). O dono natural é o PANDORA: ele expor
`registrar(tree)` e o ERIS só chamar. Envolve os dois repositórios ao mesmo
tempo, por isso ficou de fora da 0.3.0.

### Retirar o fork `discord-ext-voice-recv-dave`

**Prioridade:** Baixa | **Complexidade:** Baixa

Quando o upstream (`imayhaveborkedit/discord-ext-voice-recv`) mesclar a PR #54
(ou equivalente) e lançar versão, ou o `py-cord` ganhar recepção com DAVE,
voltar para o pacote oficial. Conferido em 2026-12-08: a PR #54 continua aberta. Histórico completo do bloqueio e do fork em
`ARQUITETURA.md`, "Voz na call: bloqueio DAVE e fork do voice_recv".

## Roadmap futuro (registrado, sem decisão de design específica ainda)

Levantado pelo usuário ao planejar o ERIS (2026-08-24), citando AmariBot
(amaribot.com/commands), Loritta (loritta.website/br/commands), TempVoice
(tempvoice.xyz) e Mudae (patreon.com/mudae) como referência - domínios de
"bot de comunidade" com uma característica em comum importante: zero
decisão de IA no caminho crítico, então cabem inteiramente no ERIS sem
depender da GAIA pra nada.

- **Economia/moeda própria** (inspirado em AmariBot/Loritta) - moeda
  virtual, recompensa por atividade, ranking. Já pensado na escolha de
  SQLite desde o início (ver ARQUITETURA.md) - esse domínio é exatamente o
  tipo de dado de alta cardinalidade que motivou a decisão.
- **Sistema de XP/nível** (AmariBot/Loritta) - progressão por atividade de
  texto/voz, leaderboard por servidor.
- **Canais de voz temporários** (TempVoice) - usuário cria um canal sob
  demanda, controla (renomear/limitar/expulsar) o próprio canal, deletado
  quando esvazia.

Nenhum dos outros itens abaixo tem escopo definido ainda - só registrado pra
não perder a ideia, mesmo espírito de "Atlas"/"ECHO" no `TODO.md` da GAIA.
Quando qualquer um for implementado, ganha tabela própria no `eris.db`
(nunca uma tabela genérica "kv" pra tudo, ver `eris/db.py`).

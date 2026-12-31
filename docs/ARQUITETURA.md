# Arquitetura do Project ERIS

Extraído da GAIA em 2026-08-24 (ver `Project G.A.I.A/assistant/docs/ECOSSISTEMA_PROJETOS.md`
-> "Project ERIS" e `docs/TODO.md` -> "Arquitetura do ecossistema"). Diferente
de MOIRAI/HESTIA (extraídos no mesmo dia), o `discord_bot.py` original não
tinha uma separação limpa entre mecânica e persona - `iniciar_bot` recebia a
própria `processar_ia` da GAIA como parâmetro, e slash commands/Intérprete/
Tutora chamavam ações reais direto de dentro do mesmo arquivo. Esta extração
teve que desenhar essa fronteira do zero, não só mover código.

## Reinícios explicados e log padrão (2026-12-24, 0.13.5)

- **Quem reiniciava o papel "principal":** de 10 a 24/12 o
  `watchdog_principal.log` tem 23 saídas não pedidas, todas com código 15. É o
  código que o `psutil` e o `os.kill` usam para terminar um processo no
  Windows. O "Reiniciar tudo" da GAIA (`scripts/reiniciar_ecossistema.py`)
  chama `proc.kill()` em cada `eris.main` e deixa o watchdog vivo para subir o
  código novo. Nas 23 vezes o ECHO, que está na mesma lista, voltou entre 8 e
  74 segundos depois. Nada a corrigir no bot: o reinício é pedido.
- **Outros códigos já vistos:** 4294967295 é `Stop-Process` (o
  `encerrar_eris.ps1` e os terminais), e 1073807364 é o Windows encerrando a
  sessão. `watchdog.explicar_saida` traduz cada um no log. O
  `crash_principal.log` segue vazio, ou seja, nenhuma queda nativa.
- **Log pelo componente `log`:** `eris/registro.py` substitui o
  redirecionador próprio e a limpeza de 30 dias. O que é só do ERIS fica em
  `main._ativar_log`: `FormatadorSemSegredos` mascara a linha já formatada,
  com a pilha do erro junto, e o INFO do discord.py fica de fora.
- **`/colecao_config`:** a rota chamava `eris.db`, que perdeu essas funções na
  extração do PANDORA, e respondia 500. A GAIA mostrava os valores padrão e
  não salvava nada. O import de `pandora.db` fica dentro da rota, como nos
  outros usos do PANDORA.

## Boot confiável (2026-12-08, 0.13.2)

- **Comandos da GAIA com nova tentativa:** a GAIA e o ERIS costumam subir
  juntos, e nos dias 6 e 7 de dezembro todas as 14 partidas do ERIS acharam a
  porta 8766 fechada. Como a lista vinha só no boot, os comandos de ação
  sumiam até o próximo reinício. Agora `obter_comandos_gaia` devolve `None`
  quando a GAIA não responde (antes, listas vazias, que não se distinguem de
  "nenhum comando") e o `on_ready` inicia `_buscar_comandos_gaia_depois`: a
  cada 15 s por até 10 min, registra e roda `tree.sync()` de novo quando a
  lista chega.
- **Log próprio do watchdog:** o `.bat` redirecionava a saída para
  `watchdog_<papel>.log`, mas a GAIA liga o watchdog com a saída descartada.
  De 12/11 a 08/12 os reinícios ficaram sem código de saída registrado.
  `_log` grava direto no arquivo, com data e hora; falha ao gravar nunca
  derruba o watchdog. Na 0.13.2 o `.bat` ainda redirecionava com `>>` para o
  mesmo arquivo, e o cmd o abre sem compartilhar escrita: o `_log` falhava
  calado quando o ERIS subia pelo `.bat`. Na 0.13.3 o `.bat` manda a saída
  para `nul` e `watchdog.main` grava o traceback de uma queda do próprio
  watchdog.
- **Saída do git no boot:** o `subprocess.run` decodificava pelo código de
  página do Windows e estragava o acento do assunto do commit; agora pede
  UTF-8.
- **Colecionador fora deste arquivo:** as seções do Colecionador (cerca de
  1.100 linhas) saíram daqui; o PANDORA é a fonte da verdade e o resumo ficou
  em "Colecionador de Personagens (resumo; detalhe no PANDORA)".

## Quiz em grupo (2026-12-06, 0.13.0)

- **Fonte das perguntas:** o TODO deixava em aberto a escolha entre uma base
  curada e a geração pela GAIA. Ficou a base curada
  (`eris/core/quiz_perguntas.json`), pela regra de que o projeto roda
  sozinho: gerar pela GAIA faria o quiz depender dela. As de palavras saem
  da CALLIOPE, que segue como extra.
- **Perguntas de palavras durante o jogo:** cada uma custa umas sete chamadas
  à CALLIOPE (exemplos da categoria certa, uma palavra de cada uma de três
  outras categorias e o `validar` de cada errada). Medido em 2026-12-06: uns
  2 s por chamada com a base fria, e ela atende uma de cada vez. Montar todas
  antes deixaria o canal parado, então `_gerar_palavras` monta durante o jogo
  e encaixa cada pergunta numa posição sorteada depois da aberta;
  `_proxima_pronta` espera só se o jogo alcançar o gerador.
- **Bônus de quem acerta primeiro:** vale a ordem de chegada (o dict de
  respostas guarda a ordem). Um instante medido com `time.monotonic` empatava
  no Windows, que tem resolução de uns 15 ms.
- **Ranking:** tabela irmã `quiz_pontos`, com o mesmo formato de
  `stop_pontos`. `db._somar_pontos` e `db._ranking` servem às duas, e o nome
  da tabela sai de um dicionário fixo, nunca de quem chama.

## Stop: partida, campeão da semana e categorias próprias (2026-12-06, 0.12.0)

- **Partida:** `stop.Partida` guarda o total de rodadas e o placar acumulado;
  cada `Rodada` aponta para a dela. O placar é a mesma mensagem da revisão,
  editada com `ViewPlacar`. A rodada sai de `_rodadas` antes do botão
  aparecer, e `iniciar` reserva o canal com `None` antes de qualquer `await`,
  então dois cliques simultâneos abrem uma rodada só.
- **Campeão da semana:** tabela `stop_anuncio` (servidor, último canal,
  última semana anunciada). Cada placar grava o canal; na primeira vez a
  semana anterior já conta como anunciada, para um servidor novo não receber
  o pódio de uma semana em que não jogou. `vigiar_campeoes` roda de hora em
  hora no papel principal e marca a semana antes de enviar: um envio que
  falha não se repete a cada hora.
- **Categorias próprias:** ficam em `config["proprias"]` com id `p_<nome>`.
  `_validador` só chama a CALLIOPE para os ids dela, então as próprias valem
  até alguém recusar e nunca entram na base da CALLIOPE. `salvar_config`
  mantém as salvas quando quem salva (a aba Stop da GAIA) não manda a chave,
  e `GET /stop_config/<guild>` devolve os nomes delas em `opcoes`, então a
  GAIA as mostra sem mudança. O teto de três vem do menu do Discord: 21
  categorias da CALLIOPE mais 3 cabem nas 25 opções.

## DM com etiqueta para apagar depois (2026-12-05, 0.11.0)

Pedido do usuário: o chat com a GAIA no Discord estava poluído (uns 60 avisos por dia, metade de água). Quem manda põe `etiqueta` na DM (`notificar_donos`, `notificar_donos_com_view`) e o ERIS guarda os objetos das mensagens em `mensagens._por_etiqueta`; `POST /apagar_etiqueta` apaga todas as daquela etiqueta. Fica só na memória: depois de reiniciar o ERIS, as antigas continuam no chat (o custo de gravar em disco não compensa para lembrete).

## Fronteira de responsabilidade

O ERIS executa tudo que exige conhecer a API/permissões/funcionamento
interno do Discord. **Nunca decide conteúdo** - o que dizer, se vale avisar,
o fraseio continua sendo persona, e fica com a GAIA.

| Domínio | Fica no ERIS | Fica na GAIA |
|---|---|---|
| Conexão/gateway | ✅ único dono do token | - |
| Donos (quem tem acesso total) | ✅ `eris.db` (SQLite) | Painel edita via HTTP |
| Filtro "vale chamar a persona?" | ✅ (`eris.core.seguranca`) | Painel edita via HTTP |
| Conteúdo da resposta | webhook reverso pede | ✅ decide sempre |
| Slash commands de ação (`/abrir` etc.) | ✅ registra o nativo, encaminha execução | ✅ roda o handler, decide o texto |
| Moderação/administração | ✅ 100% local, zero IA | - |
| Exportação de canal | ✅ | - |
| Voz (Conversa/Intérprete/Tutora) | ✅ conexão/captura/playback (`eris.core.voz_call`) | ✅ transcrição/tradução/resposta/síntese via webhook |
| Notificações proativas (Hidratação, Steam, etc.) | executa a entrega | ✅ decide se/quando/o quê |

## Os 4 pontos que precisaram de desenho novo

O `discord_bot.py` original emaranhava mecânica e persona em 4 lugares -
cada um foi decidido explicitamente antes de escrever código (conversa de
2026-08-24, antes da extração):

1. **Filtro de roteamento (on_message)** - `discord_active`/
   `server_active`/`mentions`/`target_user`/`disabled_guilds` eram config no
   `brain.json` da GAIA, lida a cada mensagem dentro do loop do bot. Agora
   vivem no `eris.db` (tabela `config_roteamento`/`guilds_desativados`) -
   o ERIS decide LOCALMENTE se uma mensagem merece virar uma chamada de
   rede, em vez de mandar toda mensagem de todo servidor (inclusive
   desativado) pra GAIA só pra ela dizer "ignora essa".
2. **Identificação de dono/autorização** - `discord_donos` migrou do
   `brain.json` pra `eris.db` (tabela `donos`). O ERIS calcula `eh_dono` e
   manda como metadado no webhook reverso - a GAIA não recalcula.
3. **Slash commands que executam ação real** (`/abrir`, `/jornalista` etc.)
   - **implementado em 2026-09-17** (`eris/bot.py::_registrar_slash_comandos_gaia`,
   `eris/integrations/gaia_webhook.py::obter_comandos_gaia`/
   `pedir_resposta_comando`): no boot do bot (papel "principal" só),
   `GET /eris/comandos` busca nome/descrição/argumento de cada comando
   direto de `core/agent/comandos.py::obter_metadados_comandos` (GAIA) -
   fonte única, a lista nunca é duplicada aqui. Cada comando vira um slash
   nativo com parâmetro sempre chamado "argumento" (mesmo raciocínio da
   versão que rodava dentro da própria GAIA antes da extração - evita gerar
   1 assinatura de função por comando). Ao executar, checa dono localmente
   (`_somente_dono`, denial ephemeral, sem round-trip à toa pra visitante) e
   encaminha `(comando, argumento, eh_dono=True, remetente_id)` pro
   `POST /eris/comando` (webhook reverso, simétrico ao `/eris/mensagem`
   já existente) - a GAIA roda o handler de sempre
   (`comandos.processar_comando`, mesma função usada pelo prefixo "/" em
   texto puro) e devolve o texto pronto; o ERIS nunca decide o que fazer,
   só fatia a resposta (`mensagens.fatiar_mensagem`) se passar do limite do
   Discord. Sem sincronização automática de comando novo - a lista só é
   buscada no boot (com nova tentativa se a GAIA ainda não subiu, ver
   "Boot confiável", 0.13.2), reiniciar o ERIS depois de um comando novo do
   lado da GAIA é esperado.
4. **Intérprete/Tutora por voz em call** - **implementado em 2026-08-25**,
   turno-a-turno (ERIS captura áudio até o silêncio → manda pra GAIA → GAIA
   transcreve/decide/sintetiza → devolve o CAMINHO local do áudio → ERIS
   toca), não streaming contínuo - cabe no mesmo padrão de webhook reverso,
   só que com áudio em vez de só texto. `eris/core/voz_call.py` (sessão de
   voz por guild, só 1 por vez já que Discord só permite 1 conexão de voz
   por servidor) + `eris/core/voz_captura.py`/`vad.py` (captura por
   participante, portados de `features/interprete/audio.py`/`core/voice/
   vad.py::VoiceFilterRMS` na GAIA). Do lado da GAIA, `features/interprete/
   sessao.py` foi reescrito pra não depender mais de `discord.py` - só
   guarda o ESTADO da tradução (contexto, idioma estrangeiro atual),
   `features/tutora/sessao_discord.py` foi removido (a lógica de turno virou
   uma função simples em `run.py`, sem precisar de estado por guild).
   Endpoints novos: `POST /eris/interprete/{iniciar,encerrar,turno}`,
   `GET /eris/tutora/status`, `POST /eris/tutora/turno`.

   **Modo Conversa adicionado no mesmo dia** - achado do usuário testando na
   prática: pedir pra ela "entrar na call" acionava sempre o Intérprete
   (única palavra-gatilho genérica era "entra"), mesmo quando o pedido era
   só bate-papo comum, sem tradução nem prática de idioma. Terceiro modo,
   mesmo padrão dos outros dois (turno-a-turno, sem sessão prévia, qualquer
   participante pode falar) - `eris.core.voz_call.SessaoVoz` ganhou um 3º
   valor de `modo` ("conversa"), endpoint novo `POST /eris/conversa/turno`.
   O gatilho por menção foi reordenado: Intérprete agora exige palavra
   EXPLÍCITA de tradução ("traduz"/"tradução"/"intérprete"); "entra"/
   "entrar"/"conversa" sozinho vira Modo Conversa, que é o comportamento que
   a maioria espera de um "entra" sem qualificação.

## Por que processo próprio (padrão IRIS/MOIRAI/HESTIA), não padrão Argus

O usuário perguntou explicitamente se o ERIS seguiria o modelo do Argus
("funciona sozinho, ganha função nova com a GAIA"). A resposta é sim NO
CONTRATO, mas não no MECANISMO: o Argus é uma biblioteca Python importada
DENTRO da própria `QApplication` da GAIA - faz sentido porque ele é
fundamentalmente um widget de interface. O núcleo do ERIS é uma conexão
assíncrona (`discord.Client`) que precisa ficar viva o tempo todo, sem
relação nenhuma com Qt - por isso processo próprio, venv próprio, HTTP,
igual IRIS/MOIRAI/HESTIA.

Isso é uma vantagem real, não só uma diferença técnica: hoje (antes da
extração), se a GAIA cai, o bot cai junto - inclusive moderação/exportação,
que não precisam de IA nenhuma pra funcionar. Com o ERIS em processo
separado, ele continua respondendo moderação/exportação com a GAIA
desligada; só a conversa (que depende da persona) informa que está
indisponível em vez de simplesmente não responder nada.

## SQLite desde o início, não JSON solto

MOIRAI/HESTIA usam JSON solto em `data/` porque o dado deles é baixa
cardinalidade (uma lista de animes/jogos rastreados). O ERIS já nasce
pensando nos domínios futuros do roadmap (economia, níveis, canais
temporários, colecionáveis - inspirados em AmariBot/Loritta/TempVoice/Mudae,
ver TODO.md) - alta cardinalidade por usuário/servidor, escrita concorrente,
consultas tipo "top 10". `sqlite3` da própria stdlib, sem dependência nova,
evita reescrever a camada de persistência quando esses domínios chegarem.

## Modo Música (2026-08-25) - fronteira com o Project ECHO

Ao planejar o roadmap futuro, foi levantada a dúvida se o Modo DJ (Project
ECHO) teria alguma sobreposição com a conexão de voz do ERIS. Na
especificação original não tinha (ECHO não tocava call nenhuma) - mas o
usuário depois pediu pra substituir o Jockie Music de verdade ("quero q
alguem seja meu dj exclusivo... qnd eu pedir uma musica, ele continue
tocando outras em sequencia na mesma vibe"), o que EXIGE tocar áudio numa
call. Fronteira aplicada, sem sobreposição:

- **ECHO nunca toca áudio** - continua só metadado/ranking (`GET /radar/
  proxima`, `echo/core/continuacao.py`). Não sabe o que é YouTube, não sabe
  o que é Discord.
- **ERIS faz TUDO que é áudio** - busca/extração via `yt-dlp`
  (`eris/core/musica.py`), conexão de voz, fila, playback. Quando a fila
  esvazia com "DJ automático" ligado, pede pra GAIA (`eris.integrations.
  gaia_webhook.pedir_proxima_musica`) uma sugestão - a GAIA repassa pro ECHO
  (`POST /eris/proxima_musica` no bridge dela, que chama `echo_client.
  sugerir_proxima_musica`) e devolve `{"artista", "titulo"}`. O ERIS busca
  ESSE nome no YouTube e toca - nunca inventa por conta própria o que vem
  depois.
- **Dedup de 2 camadas, propósitos diferentes**: o ERIS manda a lista de
  "já tocado NESTA sessão de call" (`_historico_sessao`, em memória, reseta
  quando a sessão acaba) pro ECHO excluir - resolve a queixa real do
  usuário sobre o Jockie repetir depois de um tempo. O ECHO AINDA aplica
  por baixo o dedup de 90 dias do Radar semanal (`core.recomendador.
  ranquear` chama `historico.foi_recomendada_recentemente`) como segunda
  camada, mas o de sessão é o que resolve o problema relatado.
- **Mutuamente exclusivo com Conversa/Intérprete/Tutora** (não simultâneo)
  DENTRO de uma mesma instância do ERIS - Discord só permite 1 conexão de
  voz por conta de bot por servidor. Rodar Música e voz ao mesmo tempo no
  mesmo canal exige uma 2ª instância/token de bot - ver seção abaixo.

**`/caos` (2026-08-26)** - pedido do usuário: "ERIS entra no canal de voz do
usuário e inicia uma sessão musical contínua... sem exigir artista, gênero,
música ou qualquer outra referência inicial". Mesma fronteira de sempre, só
muda QUEM inicia a busca: em vez do usuário mandar uma `query` (`/musica
tocar`), o ERIS pede pra GAIA (`gaia_webhook.pedir_semente_musica`) uma
sugestão de PARTIDA - a GAIA repassa pro ECHO (`POST /eris/musica_caos` no
bridge dela, `echo_client.sugerir_semente_musical` -> `POST /radar/semente`
no ECHO) e devolve `{"artista", "titulo"}` baseado só no perfil/histórico,
sem precisar de faixa atual. `eris/core/musica.py::iniciar_caos` delega pro
mesmo `SessaoMusica.adicionar` de sempre a partir daí - nenhum mecanismo
novo de reprodução/continuação, só a primeira busca vem do ECHO em vez do
usuário.

**`/caos` só age se NÃO tem sessão ativa (2026-08-28)** - antes, chamar
`/caos` com o ERIS já na call (mesmo pausado) reaproveitava a sessão e
enfileirava mais uma sugestão do ECHO em silêncio; usuário relatou ter
esquecido que a música já tava pausada e usado `/caos` de novo achando que
ela ainda ia entrar na call. Como `modo_continuo` já reabastece a fila
sozinho (`_avancar`/`_agendar_reabastecimento`), uma 2ª sugestão nesse caso
nunca teve função real. `iniciar_caos` agora checa `_sessoes_musica` ANTES
de chamar `_obter_ou_criar_sessao`/pedir semente ao ECHO - se já existe
sessão pro `guild_id`, devolve só um aviso ("Já tô na call tocando música
nesse servidor.", com um complemento se `sessao._vc.is_paused()`) e não
mexe em mais nada. Isso torna o bug de `_modo_aprovadas` descrito abaixo
inatingível por essa rota (documentado como estava, pela história).

**Restrição a 1 canal por servidor (2026-08-29)** - pedido do usuário:
"assim como a coleção de waifu roda em 1 canal, quero q parte de musica
tbm fique so em 1 canal configuravel". Diferente do `canal_anuncio_id` do
Colecionador (que só direciona onde o AUTO-colecionador posta os PRÓPRIOS
rolls, nunca bloqueia `/wa`/`/ha`/`/ma` em outro canal), aqui a restrição
é de verdade: `musica.obter_canal_restrito(guild_id)` (via
`_no_canal_certo_de_musica`, `eris/bot.py`) barra `/musica tocar/pular/
pausar/continuar/fila/parar/dj_automatico` e `/caos` fora do canal
configurado, respondendo ephemeral com o canal certo. `/musica aprovadas`/
`desaprovadas` ficam de FORA de propósito - consulta pessoal ephemeral,
sem áudio nem anúncio, não fazem parte do "barulho" que a restrição existe
pra conter.

Guardado em `data/musica_canal_restrito.json` (`{guild_id: canal_id}`),
NÃO em `eris.db` - só a instância "musica" (papel dedicado, ver
"Múltiplas instâncias" abaixo) registra `/musica`/`/musica_admin`/`/caos`,
e essa instância NUNCA chama `db.inicializar()` (`eris/main.py` - `db`/
ponte HTTP são exclusivos do papel "principal"). Configurável por
`/musica_admin canal <#canal>` (permissão de administrador do servidor,
mesma régua de `/colecao_admin`, checada de novo aqui - não reaproveitada
de `_registrar_slash_colecao` porque só "musica" registra este grupo) -
sem informar canal, remove a restrição; `/musica_admin ver` mostra a
config atual. Seedado direto no JSON pro servidor real (`Taverna da
Última Rodada`, guild `1388541192806989834` -> canal
`1388915991223730377`) sem precisar rodar o slash command.

**Botões ⏯️/⏭️/👍/👎/▶️/📋 na mensagem de "tocando agora" (2026-08-26/27)** -
pedido do usuário: "quando ela toca uma musica, podia aparecer botoes de
like, dislike e next", depois expandido ("Além dos controles atuais,
adicionaria: pausar/retomar, exibir a fila, tocar diretamente..."). `_tocar()`
(`eris/core/musica.py`) virou o ÚNICO lugar que anuncia a faixa no canal de
TEXTO (`SessaoMusica.text_channel`, guardado na entrada da sessão) - cobre
tanto o play imediato quanto a continuação automática (`_avancar`, sem
interaction nenhuma pra responder) de forma uniforme, em vez de só o
retorno da slash command original. `_ViewControlesMusica` (discord.ui.View,
`timeout=None`) processa cada clique, NESSA ordem (pedido do usuário):
- ⏯️ (novo, 2026-08-27) - pausa se tocando, retoma se pausado (`_vc.
  is_paused()` decide qual). Símbolo COMBINADO fixo (não troca ⏸️↔️▶️ ao
  clicar) - um emoji dinâmico colidiria visualmente com o botão de replay
  (▶️, sempre presente na mesma mensagem). Restrito a quem iniciou a sessão.
- ⏭️ chama a mesma função `pular()` de sempre (`/musica pular`), restrito a
  quem iniciou a sessão.
- 👍/👎 chamam `gaia_webhook.pedir_feedback_musica` -> `POST /eris/
  musica_feedback` no bridge da GAIA -> `echo_client.enviar_feedback_
  musica` -> `POST /radar/feedback_ao_vivo` no ECHO (cria a entrada no
  histórico na hora se a faixa nunca passou pelo Radar, resolve o gênero
  sozinho, e agora tira a faixa exata do pool - "Musicas sem voto não saem
  do pool" no ECHO). Resposta ephemeral, não interrompe a reprodução.
  Aberto a QUALQUER membro (alimenta só o perfil de quem clicou).

  🔥 **👎 também pula a faixa, restrito a quem iniciou (2026-08-29)** -
  pedido do usuário: "qnd clico no dislike, pode ja pular a musica junto
  tbm", seguido de "pode restirngir o skip do dislike a quem iniciou"
  (efeito colateral do 1º pedido - qualquer membro conseguia pular
  indiretamente via dislike, não só via ⏭️). `_dislike` sempre registra o
  VOTO (`gaia_webhook.pedir_feedback_musica`, aberto a qualquer membro,
  como sempre foi), mas só chama `pular()` quando as DUAS condições valem:
  (a) `self._artista`/`self._titulo` (identidade capturada na CONSTRUÇÃO
  da mensagem) bate com `sessao.tocando_agora` - sem isso, 👎 numa
  mensagem antiga de "tocando agora" (rolando o histórico do canal, mesmo
  cenário do ▶️ replay) pularia a música ERRADA, já que `pular()` sempre
  age sobre o que está tocando agora na sessão, não sobre a faixa da
  mensagem clicada; (b) `str(interaction.user.id) == sessao.iniciado_por`
  - mesma régua de `_somente_iniciador`/`/musica pular`, mas aplicada só
  ao EFEITO de pular, não ao voto (quem não iniciou ainda consegue dar
  👎, só não força o skip).

  🔥 **Limpeza da fila lógica por artista - adicionada e revertida no
  mesmo dia (2026-08-27)** - o requisito original do plano ("feedback
  negativo reorganiza músicas ainda não preparadas... streams já
  resolvidos permanecem") nunca tinha sido conectado no código final;
  implementei `SessaoMusica.remover_artista_da_fila_logica` pra remover da
  fila lógica tudo do mesmo artista num 👎, espelhando o `pool.
  invalidar_relacionados` do ECHO. O usuário apontou o problema de fundo:
  "um 👎 em 1 musica n pode condenar todas desse artista. Assim como o
  like n aprova todas tbm, algumas eu gosto e outras nao" - o requisito
  original do plano JÁ estava errado nessa premissa. Revertido junto com
  `pool.invalidar_relacionados` no ECHO - voto agora fica estritamente por
  FAIXA, nunca por artista.
- ▶️ (pedido do usuário: "Adicionar botão de play, para caso queira voltar
  em alguma musica que tocou") - `adicionar_por_identidade` reusa a mesma
  busca/enfileiramento de `/musica tocar`, a partir do artista/título JÁ
  guardados na View (não precisa perguntar nada). Como cada mensagem de
  "tocando agora" antiga continua no canal com seus próprios botões válidos,
  voltar numa música é só rolar até a mensagem dela e clicar. Aberto a
  qualquer membro (mesmo espírito de "adicionar à fila", não é controle de
  estado). Exige uma sessão JÁ ativa nesse servidor.
- 📋 (novo, 2026-08-27) - mesmo texto de `/musica fila`
  (`formatar_estado_fila`, compartilhado pelos dois pra não duplicar
  formatação), ephemeral. Aberto a qualquer membro (só consulta).

🔥 **Avaliação de rodada de design (2026-08-27)** - o usuário propôs trocar
👍/👎 por REAÇÕES nativas do Discord (pré-adicionadas pela ERIS, com
"estado selecionado" visual e contagem). Avaliado e adiado: reação resolve
bem o estado "você reagiu NESTA mensagem" (nativo do cliente Discord), mas
NÃO resolve "essa música já foi avaliada antes, numa mensagem ANTERIOR" -
isso é impossível pela API (reação é sempre por mensagem, o bot não pode
marcar uma reação como "já clicada" por alguém que nunca clicou nela).
Mantido como botão por ora; o "já avaliada antes" virou texto simples (ver
"(👍)"/"(👎)" abaixo) em vez de tentar simular visualmente.

**Anúncios viram `discord.Embed` com borda colorida (2026-08-27, pedido do
usuário: "queria q as mensagens do bot tivessem esse embed ou borda...
pra ficar facil diferenciar")** - texto solto no canal se misturava com o
resto da conversa. `COR_EMBED_MUSICA = discord.Color(0x4BADE8)` (mesmo
azul-claro já usado no resto do ecossistema, `ui/qt_modais/argus.py` da
GAIA) aplicado tanto no anúncio de "tocando agora" (`title`+`description`,
View de botões continua funcionando junto do embed) quanto no aviso de
lista de aprovadas esgotada - as duas mensagens PROATIVAS do canal (não
respostas ephemeral de comando, essas continuam texto simples).

**Título com link pro vídeo (2026-08-27, pedido do usuário)** - `_titulo_
com_link` (`eris/core/musica.py`) transforma o título do anúncio num link
markdown pra `faixa["url_pagina"]` (já vem de `_buscar_no_youtube`, sempre
presente numa faixa resolvida) - cai pro título em negrito puro se faltar
por algum motivo, nunca quebra o anúncio. Só na linha de "tocando agora",
não na listagem de fila (`/musica fila`/📋) - fora do escopo do pedido.

**"(👍)"/"(👎)" no final da linha de anúncio (2026-08-27)** - se a faixa que
está tocando agora já foi avaliada antes por quem INICIOU a sessão
(`SessaoMusica._sufixo_voto`, `POST /eris/musica_voto` no bridge da GAIA ->
`echo_client.obter_voto_musica` -> `GET /perfil/voto` no ECHO). Roda DEPOIS
de `self._vc.play()` já ter começado - atrasa só o texto do anúncio, nunca
o áudio (mesma regra de zero-espera-perceptível de sempre).

**Mesmo sufixo agora também em `/musica fila`/📋 (2026-08-28, pedido do
usuário: "no listar tem q por o voto se tiver, igual tem os (👍) no final
de qnd toca")** - `SessaoMusica.obter_fila` virou async e busca o voto da
faixa atual + de cada item da camada 3 (`fila`, streams já resolvidos,
`asyncio.gather` pra não serializar as chamadas) antes de montar o estado;
`formatar_estado_fila` só concatena o sufixo já pronto. Fica de fora só a
camada 2 (`fila_logica`, sem stream) - continua aparecendo como contagem
("+N já reservadas"), nunca item a item, então não tem faixa individual pra
anexar sufixo. `/musica fila` (slash command) passou a `defer()`/
`followup.send()` em vez de responder direto - a busca de voto por item é
rede, pode passar dos 3s que o Discord dá pra resposta imediata.

Views não são persistidas entre reinícios do processo (mesma limitação já
aceita pro resto do estado da sessão, `_sessoes_musica` em memória) -
botões de uma call anterior ao restart simplesmente param de responder,
consistente com a sessão em si já não existir mais.

## Buffer em 3 camadas + dono da sessão + feedback passivo (2026-08-26)

Investigando "eu mandei varias playlists, ela n se baseia nelas como meu
gosto?", o usuário pediu um redesenho completo do Modo Música pra garantir
**zero espera perceptível entre músicas** ("espera perceptível entre
músicas é fallback/falha de pré-carregamento, nunca comportamento normal
do `/caos`"). O ECHO já resolve a camada 1 (pool pessoal, 100-300, lado
dele - ver `ARQUITETURA.md` do [Project ECHO](../../Project-ECHO)). Aqui
dentro, `SessaoMusica` (`eris/core/musica.py`) ganhou mais 2 camadas:

- **Camada 2, `fila_logica`** (alvo 20-50) - identidade da faixa (artista/
  título) já puxada do pool do ECHO via `gaia_webhook.pedir_proxima_musica`/
  `pedir_semente_musica`, ainda SEM stream resolvido no YouTube.
- **Camada 3, `fila`** (alvo 5-10) - streams JÁ resolvidos (`url_stream`
  pronto), com `resolvido_em` (timestamp) pra detectar link do YouTube
  velho demais (`_STREAM_MAX_IDADE_SEGUNDOS`, 1h) e re-resolver ANTES de
  tocar, em vez de tentar tocar um link expirado.

`_avancar()` (chamado quando uma faixa termina) só CONSOME o topo da
camada 3 - nenhuma chamada de rede no caminho crítico. As 2 camadas se
reabastecem em BACKGROUND (`_repor_fila_logica`/`_resolver_streams`, via
`asyncio.create_task`, guardadas contra execução concorrente duplicada)
sempre que caem abaixo do mínimo, nunca bloqueando a reprodução atual. Cai
pra resolver a camada 2 na hora (ainda sem bloquear indefinidamente) só se
a 3 já secou, e só pede uma sugestão nova SÍNCRONA ao ECHO (mesmo caminho
de antes desta reescrita) se as duas primeiras já estiverem vazias - esse
é o fallback raro, não o caminho normal.

**Diversidade de sessão sem conhecer gênero** - o ERIS não sabe gênero
(isso é conhecimento exclusivo do ECHO), então `_penalidades_sessao` só
penaliza por ARTISTA repetido demais NESTA sessão (`_contagem_artistas_
sessao`, incrementado quando uma identidade entra na camada 2), mandado
junto em toda chamada de continuação/semente pro ECHO aplicar.

**Fila lógica persistida** (`data/fila_sessao_<guild_id>.json`) - sobrevive
a um restart do ERIS enquanto a call continua ativa, pra não perder
identidades já consumidas do pool do ECHO (cada consumo de lá é definitivo,
não tem como "devolver"). Removida quando a sessão termina de verdade
(`sair_musica`).

**Dono da sessão** (`SessaoMusica.iniciado_por`, decisão do usuário
2026-08-26 resolvendo uma contradição real: Modo Música virou social por
pessoa, mas ainda precisava de UM dono pros controles de estado) - quem
chamou `/musica tocar`/`/caos` primeiro nesse servidor. Controles de
reprodução (`/musica pular/pausar/continuar/parar/dj_automatico`, e o
botão ⏭️) checam `interaction.user.id == sessao.iniciado_por`
(`eris/bot.py::_quem_iniciou_pode`) - **adicionar à fila (`/musica tocar
<busca>`) e like/dislike continuam abertos a qualquer membro**, só o
controle de ESTADO da sessão é restrito. Sem substituto pra "dono da
Galateia" (a instância "musica" não carrega `eris.db`/lista de donos,
papel sem moderação) - se quem iniciou sair e não voltar, ninguém mais
controla a sessão até ela ser reiniciada; aceito como limitação conhecida.

**`/musica tocar` sem parâmetro toca as aprovadas** (pedido do usuário:
"o musica tocar, se n passar parametro, começa a tocar as musicas q
aprovei, ate terminar todas") - `musica.tocar_aprovadas` puxa a lista de
👍 de quem chamou (`gaia_webhook.pedir_aprovadas_musica`), usa como seed
fixa da fila lógica (`_modo_aprovadas=True`) e AVISA + PARA ao esgotar, em
vez de cair pro pool/`/caos` como o modo contínuo normal faz - é uma lista
fechada, não uma sessão infinita. `/musica aprovadas`/`/musica
desaprovadas` listam o que cada pessoa já avaliou.

**Paginação + troca de voto na lista (2026-08-28)** - pedido do usuário: "a
lista de musicas com like e dislike supera muito 25, tem q criar paginas e
permitir alterar" (o ECHO nunca teve teto - `historico.obter_aprovadas`/
`obter_desaprovadas` sempre devolveram a lista inteira; o corte era só o
`faixas[:25]` do lado do ERIS, silencioso). `musica.ViewListaVotos` pagina
de verdade (25 por página, mesmo teto do `discord.ui.Select` - dá pra usar
a página inteira como opções) com botões ◀️/▶️ reconstruindo o select a
cada troca de página. Escolher uma faixa no select abre `_ViewTrocarVoto`
numa resposta ephemeral à parte, com botões Aprovar/Desaprovar (o que já
reflete o voto atual da faixa vem desabilitado) - reaproveita o MESMO
`gaia_webhook.pedir_feedback_musica` que os botões 👍/👎 de "tocando agora"
já usam, nenhuma rota nova na GAIA/ECHO. Diferente do 👎 de "tocando agora"
(ver acima), Desaprovar aqui NUNCA pula nada - a lista não sabe em qual
guild/sessão de voz a faixa está tocando (se estiver).

**Feedback passivo (sinal fraco)** - `SessaoMusica._tocar` guarda
`_inicio_atual` (`time.monotonic()`) e reseta `_pulado_manualmente`;
`pular()` marca esse flag ANTES de `.stop()` (distingue skip manual de fim
natural, já que o callback `after` do discord.py dispara igual nos dois
casos). No início de `_avancar()`, ANTES de qualquer branch/recursão,
captura e LIMPA `tocando_agora`/`_inicio_atual`/`_pulado_manualmente` da
faixa que acabou de terminar e manda `gaia_webhook.pedir_feedback_passivo_
musica` em background (fração tocada = tempo decorrido / `duracao_
segundos` do yt-dlp) - atribuído a `iniciado_por` (o sinal é sobre a vibe
da SESSÃO, não dá pra saber quem na call efetivamente ouviu). Achado ao
revisar: capturar DEPOIS de uma branch que recursa (`await self._avancar()`
de novo, quando um stream expirado não re-resolve ou uma identidade não
acha nada no YouTube) mandaria o MESMO evento passivo duplicado - corrigido
limpando o estado antes de qualquer recursão possível.

## Canal de anúncio de música sempre fixo no configurado (2026-08-30)

Pedido do usuário depois de reportar `/caos`/comandos do Colecionador
"sempre respondendo no canal definido" - na 1ª leitura pareceu bug
(`SessaoMusica.text_channel` gravado só na criação, nunca atualizado -
uma sessão antiga continuava anunciando "Tocando: X" pro canal de quando
começou, mesmo que `/musica tocar`/`/caos` fossem chamados de outro canal
depois), mas uma pergunta direta revelou que era o comportamento
DESEJADO, só faltava aplicar CONSISTENTEMENTE: "quero q tudo relacionado
a musica so seja respondido no canal de musica definido, independente se
mandar o comando em outro canal".

**Antes**: `_no_canal_certo_de_musica` BLOQUEAVA `/musica <ação>`/`/caos`
fora de 1 canal configurável (`/musica canal`), recusando com "só funciona
em #X". **Agora**: função removida, substituída por `_canal_anuncio_
musica(interaction)` (resolve o canal configurado, senão cai no de
onde veio o comando) + `_responder_no_canal_de_musica(interaction, texto)`
- comandos funcionam de QUALQUER canal; se o canal resolvido for
DIFERENTE de onde o comando saiu, a interação vira um ack ephemeral
silencioso (apagado em seguida) e o texto de verdade vai como mensagem
comum pro canal configurado (`canal.send(...)`) - não dá pra fazer uma
resposta de interação aparecer num canal diferente de onde ela nasceu,
limitação da própria API do Discord. `_obter_ou_criar_sessao` também
passou a reatribuir `sessao.text_channel` toda vez que um comando roda
numa sessão JÁ ativa (antes só gravava na criação).

Mesmo fix aplicado ao Colecionador (agora em
[Project-PANDORA](../../Project-PANDORA), ver `ARQUITETURA.md` de lá,
`gacha.enviar_resultados`) - telas ephemeral (perfil, wishlist, trocas,
Prova de Soulmate) ficam de fora, Discord não permite redirecionar
mensagens ephemeral pra outro canal.

## Comportamento conhecido: sessão de música "fantasma" na call após "Reiniciar Ecossistema Completo" (2026-08-27)

Observado pelo usuário: "ela estava em call qnd reiniciei, ela parou a
musica mas continuou na sala". Investigado no lado da GAIA
(`scripts/reiniciar_ecossistema.py`) - o restart mata o processo do ERIS
com `psutil.proc.kill()` (`TerminateProcess`, término ABRUPTO, sem
handshake). Isso explica os dois sintomas juntos: o ÁUDIO para na hora
(processo morto, stream cortado), mas a PRESENÇA na call de voz do
Discord não - `SessaoMusica.sair()`/`self._vc.disconnect()` nunca chegam
a rodar (nenhum código de limpeza roda num kill duro), então o Discord só
derruba essa presença de voz quando o PRÓPRIO timeout dele expira
(minutos, não imediato) - diferente da presença de TEXTO (online/offline),
que cai rápido via perda de heartbeat do gateway. Confirmado via PID: os 4
processos do ERIS (principal + música, launcher uv + processo real) trocam
de PID a cada restart - o kill funciona de verdade, não é processo zumbi.
Estado da sessão (`_sessoes_musica`, em memória) também se perde no
restart - o ERIS novo não sabe que "estava" numa call, não reconecta
sozinho. Aceito como limitação conhecida por ora (mesma natureza do "views
não são persistidas entre reinícios" já documentado acima) - resolver de
verdade exigiria um desligamento GRACIOSO do ERIS antes do kill (endpoint
HTTP pra pedir shutdown limpo, com `sessao.sair()` em todas as sessões
ativas antes de sair do processo), não implementado ainda.

## Bug real: `/caos` depois de `/musica tocar` (aprovadas) ficava preso no modo errado (2026-08-27, rota removida em 2026-08-28)

Histórico - `/caos` não chega mais a reaproveitar uma sessão já ativa (ver
"`/caos` só age se NÃO tem sessão ativa" acima), então este cenário não
ocorre mais. Mantido pelo valor histórico do diagnóstico.

Usuário reportou: "assim q eu uso o /caos, ele tem de ignorar tudo p tras e
seguir a logica do /caos, atualmente ele ta repetindo a msg... O caos so ta
tocando 1 musica". Causa raiz: `iniciar_caos` chama `_obter_ou_criar_
sessao`, que REAPROVEITA a sessão já ativa se ela existir (em vez de criar
uma nova) - se essa sessão tinha começado antes por `/musica tocar` sem
parâmetro (`tocar_aprovadas`, que seta `SessaoMusica._modo_aprovadas =
True`), `iniciar_caos` nunca resetava essa flag. Duas consequências: (1)
`_avancar()` continuava tratando a sessão como "lista fechada de
aprovadas" - ao esvaziar os buffers, sempre caía no branch `if self.
_modo_aprovadas:` (aviso de esgotado + `return`), nunca no fallback de DJ
contínuo normal do `/caos`; (2) `_agendar_reabastecimento` pula
`_repor_fila_logica` inteiro quando `_modo_aprovadas` é True, então a fila
lógica nunca era reabastecida - por isso só 1 música tocava. Corrigido:
`iniciar_caos` agora seta `sessao._modo_aprovadas = False` logo depois de
obter/criar a sessão, antes de pedir a semente pro ECHO.

## Bug real: dedup de sessão nunca batia, mesma música repetia (2026-08-26)

Usuário reportou: "Caos esta demorando para iniciar e esta repetindo
sempre a msm musica, quando pulo para a proxima pelo botão tbm" - log de
produção confirmou "Maroon 5 - Payphone ft. Wiz Khalifa (Explicit)
(Official Music Video)" tocando 3x SEGUIDAS. Causa raiz: `_registrar_
historico`/o pedido de próxima sugestão usavam `faixa["artista"]`/
`faixa["titulo"]` como o YOUTUBE devolveu (uploader do canal + título cru
do vídeo, cheio de "(Official Video)"/"ft. Fulano"/variações de
remaster) - a lista de exclusão de sessão mandada pro ECHO nunca batia
com o "artista::título" LIMPO que o próprio ECHO usa nos candidatos dele
(ex.: `"maroon 5vevo::maroon 5 - payphone ft. wiz khalifa (explicit)
(official music video)"` no lugar de `"maroon 5::payphone"`) - a exclusão
de sessão inteira era, na prática, um no-op silencioso.

Corrigido: `_buscar_sugestao_no_youtube` (novo, `eris/core/musica.py`)
busca no YouTube mas SOBRESCREVE o artista/título da faixa resultante
pro valor limpo que o ECHO sugeriu, ANTES de tocar/registrar no
histórico de sessão. Usado tanto por `_avancar` (continuação automática)
quanto por `iniciar_caos` (`/caos`) - as duas únicas origens de faixa que
vêm de uma sugestão do ECHO (busca livre via `/musica tocar` continua
usando o texto cru do YouTube, não tem "valor limpo" alternativo pra
usar). Validado simulando o cenário exato do bug (YouTube devolvendo
título sujo, artista final confirmado como o limpo do ECHO).

## Múltiplas instâncias (2026-08-26) - Música e voz simultâneas no mesmo canal

Pergunta real do usuário ao ver o Modo Música pronto: dá pra ter um ERIS
tocando música e outro conversando/traduzindo AO MESMO TEMPO no MESMO
canal (mesmo espírito do Jockie, que usa 4 bots separados - Jockie Music/
Music 1/2/3)? Sim - o limite do Discord é 1 conexão de voz por CONTA de
bot por servidor, não por canal; duas contas diferentes podem estar no
mesmo canal ao mesmo tempo. O usuário criou uma 2ª aplicação/bot no
Developer Portal (`ERIS#0983`, token próprio) - o código ficou modular o
bastante (Música e voz já eram mutuamente exclusivas DENTRO de uma
instância) pra isso ser só um parâmetro de papel, não reescrita.

- **`eris/main.py`** detecta o papel por argv (`python -m eris.main` =
  "principal", `python -m eris.main musica` = "musica") - não por variável
  de ambiente, pra não colidir com o `override=True` do `load_dotenv` (uma
  variável setada no processo pai venceria o `.env` local em silêncio,
  mesmo bug já corrigido no HESTIA/MOIRAI/GAIA). Papel "musica" carrega
  `.env.musica` (token PRÓPRIO, template em `.env.musica.example`) em vez
  de `.env`, usa uma porta de instância única separada
  (`PORTA_INSTANCIA_UNICA_MUSICA = 8779`, `eris/config.py`) e PULA
  `db.inicializar()`/a ponte HTTP (`api_bridge.py`, porta 8772 já ocupada
  pela instância "principal") - sem moderação/donos, a GAIA nunca precisa
  chamar DENTRO dessa instância, só ela chamando a GAIA
  (`gaia_webhook.pedir_proxima_musica`).
- **`eris/bot.py::iniciar_bot(token, papel="principal")`** condiciona no
  papel: intents privilegiadas (`message_content`/`members`) e os grupos
  `/moderacao`, `/mensagem`, `/canal`, `/cargo`, `/exportar`,
  `/conversar`, `/interprete`, `/tutora`, além do handler `on_message`
  (texto livre/webhook pra GAIA) e `on_guild_join`/`on_guild_remove`
  (cache de guilds, usa `db`) só existem no papel "principal". `/musica`/
  `/caos` são o INVERSO - exclusivos do papel "musica" (achado pelo
  usuário 2026-08-26: "pq a gaia e a eris tem /caos? N deveria ser apenas
  da eris?" - antes registrava sem checar papel, então a instância
  "principal" também tinha os comandos, e um clique errado nela ocupava o
  único slot de voz dela com música, derrubando Conversa/Intérprete/Tutora
  até parar - exatamente o que a 2ª instância existe pra evitar).
  `on_voice_state_update` (sair sozinho de call vazia) é o único que vale
  pros dois papéis de propósito - já era agnóstico, checa `voz_call.
  canal_ativo` OU `musica.canal_ativo` (na instância "principal", `musica.
  canal_ativo` nunca é diferente de None, já que ela não cria sessão de
  música nenhuma - checagem inofensiva, não removida por simplicidade).
- **Validado numa call real (2026-08-26)**: as 2 instâncias JUNTAS no
  MESMO canal - `ERIS#0983` tocando música (`/musica tocar`) enquanto a
  instância "principal" respondia por voz no Modo Conversa ao mesmo tempo,
  confirmado pelo usuário ("consegui usar as 2 ao msm tempo, e gaia me
  respondeu... e a eris tocando musica"). GAIA sobe as duas sozinha no
  boot desde então (`garantir_eris_rodando`/`garantir_eris_musica_rodando`,
  `Project G.A.I.A/assistant/integrations/iris_bridge.py`).
- **Decisão de `data/eris.db`**: NÃO compartilhado - a instância "musica"
  nem chama `db.inicializar()`, então não tem tabela nenhuma. Donos/config
  de roteamento continuam só na instância "principal" (ela decide quem é
  dono pra fins de moderação/DM; `/musica` é aberto a qualquer membro em
  ambas, sem checar `db`).

## Colecionador de Personagens (resumo; detalhe no PANDORA)

O Colecionador nasceu no ERIS em 2026-08-29 e foi extraído no mesmo dia para o
[Project PANDORA](../../Project-PANDORA), que é a fonte da verdade sobre regras,
painéis, economia e banco (`Project-PANDORA/docs/ARQUITETURA.md`). O ERIS só:

- importa o pacote em tempo de execução (`_carregar_pandora` em `eris/bot.py`);
- chama `pandora.comandos.registrar(tree)`, que traz `/pandora`, `/wa`,
  `/loja`, `/pandora_admin` e afins. Até a 0.13.3 esses comandos moravam
  aqui (`eris/comandos_pandora.py`); mudar uma regra pedia PR nos dois
  repositórios, e o `/loja garantir` chegou a cobrar sem o desconto que o
  PANDORA 0.4.0 criou. Desde a 0.13.4 (PANDORA 0.5.0) moram lá;
- liga os agendadores (auto-colecionador, catálogo, World Boss, batalha) no `on_ready`.

Lição do Discord que vale para todo o ERIS: comando que faz trabalho lento chama
`interaction.response.defer()` antes, senão o Discord corta em 3 s e mostra
"aplicativo não respondeu" (o roll era consumido sem aparecer, 2026-08-29).

O texto completo das seções antigas (painel `/waifu`, WiShards, Loja, Soulmate,
validação de classes e o `/merge`) ficou em `git show v0.13.1:docs/ARQUITETURA.md`.

## Bandeja do sistema + inicialização escondida + watchdog (2026-08-30)

Pedido original do usuário: "n quero terminais abertos p cd bot online,
oculta isso. Cria um icone na bandeja qq coisa." - até aqui, as 2 instâncias
(principal/música) só existiam via `python -m eris.main`/`eris.main musica`
digitado direto num terminal (ver README.md, "Uso standalone"), então cada
uma vivia presa a uma janela de console aberta o tempo todo - fechar a
janela por engano derrubava o bot, e não tinha jeito de fechar/reiniciar sem
matar o processo via Gerenciador de Tarefas.

**1ª versão (revertida no mesmo dia) dava 1 ícone de bandeja POR instância**
(um círculo gerado em código, depois trocado pelo ícone oficial - Maçã
Dourada da Discórdia) - usuário corrigiu: "Vc criou 2 eris, falei q era p
criar apenas 1 contendo as 2". Perguntado se preferia fundir os 2 papéis num
processo só (1 ícone de verdade) ou manter os 2 processos com só 1 ícone
visível, o usuário trouxe um dado novo: "esse tanto de mudança na pandora q
fizemos recentemente, o bot de musica ficava caindo direto. Quero evitar
isso tbm" - fundir num processo só arriscaria derrubar o "principal" JUNTO
numa queda do "musica" (justo o papel com histórico recente de
instabilidade), então a solução final manteve o isolamento de processo e
resolveu as 2 pontas (ícone único + música parar de cair sem se recuperar)
separadamente:

1. **`eris/watchdog.py`** (novo) - mesmo padrão/motivo do watchdog da GAIA
   (`Project G.A.I.A/assistant/scripts/watchdog.py`, recomendação de
   HoppouAI/ProjectGabriel-Remastered): sobe `python -m eris.main [musica]`
   como subprocesso, e se ele cair, reinicia sozinho com BACKOFF
   EXPONENCIAL (5s → ×3 até 300s, resetado se ficou de pé mais de 60s antes
   de cair) - ataca a raiz do "ficava caindo direto" independente de
   qualquer ícone: antes, uma queda do papel música simplesmente tirava o
   bot do ar até alguém notar e subir de novo na mão. Convenção de código de
   saída IDÊNTICA à da GAIA de propósito (`EXIT_CODE_REINICIAR=42` reinicia
   IMEDIATO sem esperar backoff, `EXIT_CODE_FECHAR=43` não reinicia,
   qualquer outro código conta como crash). `eris/main.py` usa
   `EXIT_CODE_FECHAR` (não um código genérico) nos 2 casos que NÃO são
   crash de verdade - token ausente e instância duplicada detectada
   (`_garantir_instancia_unica`) - sem isso, o watchdog entenderia esses
   erros de configuração como falha transitória e tentaria de novo pra
   sempre, perdendo a corrida da porta a cada tentativa.
2. **`iniciar_eris.bat`/`iniciar_eris_oculto.vbs`** - o `.bat` agora sobe as
   2 instâncias via `pythonw.exe -m eris.watchdog`/`... musica` (era `-m
   eris.main` direto antes do watchdog existir) - `pythonw.exe`, não
   `python.exe`, sem console; a saída do PRÓPRIO watchdog (não do ERIS, que
   já se loga sozinho, ver `main._ativar_log`) vai pra
   `watchdog_principal.log`/`watchdog_musica.log` (desde a 0.13.2 gravado
   pelo próprio watchdog, ver "Boot confiável"). O `.vbs` esconde
   o console do PRÓPRIO `.bat` (mesmo padrão do `iniciar_galateia_oculto.vbs`
   da GAIA). `encerrar_eris.ps1` mata por `CommandLine` (agora também casa
   `eris\.watchdog`, além de `Project-ERIS`/`eris\.main`).
3. **`eris/tray.py`** - **só o papel "principal" sobe um ícone de bandeja de
   verdade** (ícone oficial do ERIS, Maçã Dourada da Discórdia,
   `assets/icone_eris.png`); o "musica" sobe sem UI nenhuma, só um listener
   de controle remoto (`PORTA_CONTROLE_MUSICA=8780`, TCP local, comando de
   texto simples `FECHAR`/`REINICIAR` numa linha) que o menu do "principal"
   usa - "Reiniciar música"/"Fechar música" conectam nessa porta e mandam o
   comando; "Música: rodando/parada" no menu sonda
   `PORTA_INSTANCIA_UNICA_MUSICA` (mesmo truque de bind-falha-significa-
   ocupado já usado pra travar instância única, e pelo
   `voz_local_supervisor.py` da GAIA). "Ver logs" do "principal" já cobre as
   2 instâncias - `_ativar_log` (`eris/main.py`) escreve ambas no
   MESMO `logs/AAAA-MM-DD.log`, não precisa de item separado.

**Fechar/Reiniciar (local no "principal" OU remoto vindo de um comando pro
"musica") precisam encerrar o bot de verdade, não só a UI**: `eris/tray.py`
reaproveita o MESMO padrão já usado por `eris/api_bridge.py` pra falar com o
loop do bot de fora dele - `bot.loop_atual()`/`bot.cliente_conectado()` +
`asyncio.run_coroutine_threadsafe(client.close(), loop)` - fechar o client
faz `asyncio.run(bot.iniciar_bot(...))` (`eris/main.py`) retornar sozinho.
Uma função `_encerrar(icon, codigo)` unificada guarda o `codigo` desejado
(`tray.codigo_saida()`) - `main()` sai do processo com ele DEPOIS do
`asyncio.run` retornar, e é esse código que o watchdog externo usa pra
decidir reiniciar ou não (ver item 1). Uma rede de segurança
(`threading.Timer` de 5s → `os._exit(codigo)`, JÁ com o código certo) força
a saída mesmo assim se o bot não tiver conectado ainda ou o `close()`
travar. Diferente da 1ª versão, "Reiniciar" NÃO sobe mais um processo novo
manualmente antes de fechar - com o watchdog de pé, só sair com
`EXIT_CODE_REINICIAR` já é suficiente pra ele subir a substituição sozinho,
imediatamente (sem esperar backoff).

Dependência opcional em espírito, mas instalada por padrão
(`pyproject.toml`) - se `pystray`/`Pillow` faltarem por algum motivo (venv
quebrada, por exemplo), `tray.iniciar` só imprime um aviso no log e o bot
segue rodando normal sem ícone (o listener de controle remoto da música
independe dessas libs, continua funcionando).

## Diagnóstico de saída silenciosa + horário nos logs (2026-09-02)

Achado real: os 2 `eris.watchdog` morreram de vez num dia (nenhum dos 2
supervisores vivo, "principal" fora do ar, "música" tocando órfão sem rede
de segurança) - restaurado via `encerrar_eris.ps1` + `iniciar_eris.bat`.
Investigando o motivo de "principal" ter caído 4x sozinho antes disso
(sempre código 15, que não é nenhum dos 2 códigos intencionais do projeto,
42/43) - sem NENHUM rastro: nem traceback em `logs/AAAA-MM-DD.log`, nem
crash reportado no Event Viewer do Windows. Isso descarta uma exceção
Python normal (teria log) e um crash nativo relatado pelo Windows (teria
evento) - sobra "algo terminou o processo sem Python conseguir reagir".

- **Horário por linha** (pedido do usuário: "coloca horario tbm no log"), no
  log do dia e no do watchdog. Desde a 0.13.5 vem do componente `log`.
- **Exceções não tratadas** da thread principal e das de fundo vão para o log
  com a pilha (também pelo componente desde a 0.13.5).
- **`faulthandler`** (`eris/main.py::_ativar_diagnostico_de_saida`) grava em
  `crash_<papel>.log` a pilha de todas as threads numa queda nativa (opus,
  PyNaCl), que nem chega ao `sys.excepthook`.
- **Linha "Encerrando de propósito"** antes do `sys.exit` de `main()`: se ela
  não aparece, o processo morreu por outro caminho.
- O código 15 foi explicado em 2026-12-24, ver "Reinícios explicados e log
  padrão": é um encerramento feito por outro programa.

## Migração do Colecionador nunca rodava em produção (2026-09-02)

Causa raiz achada depois de 2 incidentes ao vivo no mesmo dia (Séries
Favoritas - `colecao_series_favoritas_bonus` não existia - e depois a
coluna `cooldown_batalha_ativo`, ambas sumindo mesmo com `pandora/db.py`
já atualizado e o boot terminando sem erro nenhum). As 2 primeiras
tentativas de diagnóstico (contar tabelas, depois investigar venv/
bytecode/race condition) estavam rastreando o sintoma errado - a causa é
bem mais simples e some qualquer dúvida:

**`main()` só chamava `db.inicializar()` - e esse `db` é `eris.db`** (`from
eris import bot, db, tray`, topo do arquivo), o núcleo PEQUENO do PRÓPRIO
ERIS (donos/roteamento/auditoria/cache de guilds, ~219 linhas depois da
extração do Colecionador em 2026-08-29) - **sem relação nenhuma** com o
schema do Colecionador. `colecao_db.inicializar()` (a migração de
verdade, `pandora.db`, mesmo alias usado em `eris/bot.py`: `from pandora
import db as colecao_db`) **nunca foi chamada em lugar nenhum do boot do
ERIS**. O schema do Colecionador só existia em produção porque o script
de migração ONE-SHOT da extração (`migrar_de_eris.py`, 2026-08-29) rodou
`pandora.db.inicializar()` uma única vez - toda mudança de schema feita
NO PANDORA depois disso (World Boss/Perfil/Séries Favoritas/Merge/cooldown
de Batalha, todas de hoje) nunca foi aplicada automaticamente; só existia
quando EU rodava a migração manualmente pra investigar cada incidente,
mascarando o problema real a cada vez.

Corrigido:
- `eris/main.py` importa `pandora.db as colecao_db` (novo) e `main()`
  chama `colecao_db.inicializar()` de verdade, junto do `db.inicializar()`
  original (que continua válido - `eris.db` tem seu próprio schema
  pequeno, não foi tocado).
- `_verificar_migracao_completa()` (nova, chamada logo depois) - rede de
  segurança: confere as colunas de `colecao_db._NOVAS_COLUNAS_CONFIG_
  COLECAO` de verdade + as tabelas de Séries Favoritas; se algo faltar
  (não deveria mais faltar nada, mas "não confiar cegamente que rodou sem
  erro = aplicou" depois desse achado), tenta `colecao_db.inicializar()`
  de novo antes de só logar o alerta.
- **Validado**: simulei um schema propositalmente desatualizado (removi a
  tabela + renomeei/recriei a coluna faltando) numa cópia do banco real,
  rodei o boot corrigido e confirmei que `colecao_db.inicializar()` já
  resolve tudo sozinho, com `_verificar_migracao_completa` confirmando
  "nada faltando" depois. Nunca testado no boot real do Discord ainda -
  próximo restart de produção é a validação final.

## Modo Música retoma sozinha após reinício (2026-09-04)

Pedido do usuário depois de perceber o problema durante um deploy do
PANDORA: "qnd vc reinicia, a eris para de tocar musica, e n volta mais.
Se n tiver como separar p reiniciar so parte do pandora, tem como pelo
menos fazer ela voltar a tocar musica q estava tocando qnd voltar?".
Investigação achou os DOIS: dava pra separar (ver "Restart separado do
papel 'principal'" abaixo) E dava pra fazer resumir sozinha - as duas
coisas foram feitas.

**Antes**: `_carregar_fila_logica_persistida`/`_salvar_fila_logica_
persistida` (`fila_sessao_<guild>.json`) já persistiam a fila de
IDENTIDADES (camada 2, `fila_logica`) desde 2026-08-26 - "sobrevive a um
restart enquanto a call continua ativa" - mas só isso: nada persistia
QUAL canal de voz estava tocando, quem iniciou, nem a faixa que estava
tocando NA HORA da queda. Um restart perdia a conexão de voz de vez;
`SessaoMusica` só era recriada quando um comando manual (`/musica tocar`
etc.) chamava `_obter_ou_criar_sessao` de novo - nada automático.

**Depois**: o arquivo virou `sessao_musica_<guild>.json` com o estado
COMPLETO - `canal_id`, `text_channel_id`, `iniciado_por`, `modo_continuo`,
`modo_aprovadas`, `tocando_agora` E `fila_logica` (`_salvar_estado_
sessao(sessao)`, novo, substitui a função antiga em todo call site).
Salvo não só quando a fila muda, mas também no FIM de `SessaoMusica.
_tocar()` - é o ponto que faltava pra `tocando_agora` nunca ficar
desatualizado em disco.

`eris.core.musica.retomar_sessoes_persistidas(client)` (novo) - chamada
1x no `on_ready` do papel "musica" (`eris/bot.py`, guardada por
`_musica_retomada` pra nunca repetir numa reconexão do discord.py). Varre
`data/sessao_musica_*.json` (1 arquivo por servidor) e, pra cada um:
1. Resolve o `guild`/canal de voz via `client.get_guild`/`get_channel` -
   se qualquer um sumiu, limpa o arquivo e segue pro próximo.
2. Só resume se o canal ainda tem alguém DE VERDADE nele (`any(not m.bot
   for m in canal.members)`, mesmo critério de sempre usado em `on_voice_
   state_update` pra nunca ficar tocando sozinha numa call vazia) - senão
   também limpa o arquivo (a sessão morreu de vez, não faz sentido
   guardar pra sempre esperando alguém entrar).
3. Reconstrói uma `SessaoMusica` nova, restaura `modo_continuo`/
   `_modo_aprovadas`/`fila_logica`, reconecta (`entrar()`) no canal.
4. A faixa que estava tocando (`tocando_agora`) entra no TOPO da fila de
   streams (`fila`, camada 3) e `_avancar()` é chamado manualmente (o
   equivalente de "a faixa anterior acabou, toca a próxima") - ela toca
   de novo desde o INÍCIO, não do segundo exato de antes (exigiria seek
   de verdade no ffmpeg, fora de escopo aqui). Se o link do YouTube já
   expirou nesse meio tempo, o tratamento de `_stream_expirado` que já
   existia em `_avancar` resolve de novo sozinho, sem código novo pra
   isso.

**Validado** com mocks de Discord (`Client`/`Guild`/`VoiceChannel`
falsos, sem precisar de uma call real): save/load/remove do estado batem
certo; canal com alguém de verdade reconecta e chama `play()` na faixa
persistida; canal só com bots (ninguém de verdade) não resume e limpa o
arquivo sozinho.

## Restart separado do papel "principal" - sem derrubar a música (2026-09-04)

Mesmo pedido do usuário acima ("Se n tiver como separar p reiniciar so
parte do pandora..."). PANDORA/Colecionador (`_registrar_slash_colecao`,
`colecao_db.inicializar()`) só carrega no papel "principal"
(`eris/bot.py::iniciar_bot`) - o papel "musica" nunca importa/usa esse
código, só registra `/musica`/`/caos`. Ou seja: **um deploy que só muda
código do PANDORA nunca precisava derrubar o papel "musica"** - a música
tocando numa call nunca precisava parar por causa disso. O que faltava
era só a FERRAMENTA pra fazer isso de forma direcionada (até aqui,
`encerrar_eris.ps1`/`iniciar_eris.bat` sempre miravam os 2 papéis juntos).

- `encerrar_eris.ps1` ganhou `-Papel principal|musica|todos` (default
  `todos`, comportamento de sempre) - filtra a lista de processos-alvo
  por `CommandLine` (mesmo padrão de sempre: nunca mata processo por nome
  cru, só por conter `Project-ERIS`/`eris.main`/`eris.watchdog` E,
  quando um papel específico é pedido, também `musica` presente/ausente).
- `iniciar_eris.bat` ganhou um argumento posicional opcional
  (`principal`/`musica`) - sem argumento sobe os 2 watchdogs de sempre;
  com um papel específico, sobe só aquele.
- Nomenclatura "completo" -> "principal" no mesmo dia (ver seção própria
  abaixo) - **não é a mesma mudança**, só coincidiu na mesma sessão.

## Papel "completo" -> "principal" (2026-09-04)

Pedido do usuário refletindo sobre a nomenclatura: "Faz sentido esse nome
'Completo'?" - discutido que o nome nunca quis dizer "faz literalmente
tudo", só "tudo MENOS o que foi separado pro Modo Música" (moderação,
PANDORA/Colecionador, voz de Conversa/Intérprete/Tutora, texto livre) -
nome que sobrou de quando só existia 1 bot fazendo tudo, antes do Modo
Música ser extraído (2026-08-26). Resposta: "Pode renomear para
Principal".

Renomeado em `eris/main.py` (`PAPEL`), `eris/bot.py` (`iniciar_bot`,
variável local `principal`), `eris/watchdog.py` (`_papel_do_argv`),
`eris/tray.py` (ícone/menu/thread), `eris/config.py` (comentários) - e,
cross-repo, `Project-PANDORA/pandora/auto_colecionador.py`
(`HORARIOS_POR_PAPEL`, a chave PRECISA bater com o `papel` que `eris/
bot.py` passa pro `AutoColecionador`). Arquivo de log do watchdog também
migrou (`watchdog_completo.log` -> `watchdog_principal.log` - o antigo
fica no lugar como histórico morto, só para de ser escrito).
`README.md`/`TODO.md` atualizados nas menções ao PAPEL (as ocorrências de
"completo" como adjetivo comum - "histórico completo", "detalhe
completo" etc. - ficaram como estavam, não são o nome do papel).
`CHANGELOG.md` NÃO foi reescrito - entradas antigas continuam citando
"completo", que era o nome válido na época de cada entrada.

**Validado**: boot real dos 2 papéis mostra `Bot conectado como GAIA#9308
(papel "principal")` no log; `HORARIOS_POR_PAPEL.get("principal")`
resolve certo (o auto-colecionador da conta de bot GAIA depende disso
pra saber o horário de roll/claim - uma chave desalinhada deixaria
`self.horarios` como `None` e o loop nunca dispararia, silenciosamente).

## Categorias novas do Stop (2026-12-04, 0.10.0)

`stop.CATEGORIAS` passou de 12 para 21, com os ids que a CALLIOPE 0.13.0
criou (cantor, ator, adjetivo, verbo, esporte, carro, novela, game,
personagem). O padrão de quem nunca configurou é `CATEGORIAS_PADRAO`, as 12
antigas: o usuário escolheu deixar as novas desmarcadas, porque sem a
CALLIOPE categorias abertas como Adjetivo e Verbo dependem só do voto.
Servidor com configuração salva mantém a lista dele. 21 cabe no menu do
`/stop config` (o Discord aceita até 25 opções); a aba Stop da GAIA recebe a
lista por `opcoes_config` e não precisou mudar.

## Config do Stop na ponte HTTP (2026-12-04, 0.9.0)

A janela do Discord na GAIA ganhou a aba Stop, no mesmo desenho da aba
Pandora: o ajuste mora no ERIS e a GAIA é só mais uma tela para ele, porque o
ERIS precisa funcionar sem a GAIA (o `/stop config` continua). As rotas
`GET /stop_config/<guild_id>` e `POST /stop_config` passam por
`stop.config`/`stop.salvar_config`, a mesma validação do painel no Discord, e
o GET manda junto `stop.opcoes_config()` para a GAIA não repetir a lista de
categorias e tempos.

## Stop: letra legível, configurações e grafia (2026-12-04, 0.8.0)

- **Letra I e l:** a primeira rodada real sorteou o I, e o jogador leu l,
  porque na fonte do Discord as duas são iguais e o texto do embed não aceita
  outra fonte. A letra sai em `letra.png` (`stop.imagem_letra`, Pillow, 160 px,
  Verdana Bold do Windows, em que o I tem serifas) como miniatura do embed,
  e o texto mostra as duas formas ("I · i"). A Atkinson Hyperlegible foi a
  primeira ideia, mas exigiria baixar a fonte; a Verdana já vem no Windows e
  resolve. Edições da mensagem mantêm o anexo; mensagens novas mandam o
  arquivo de novo.
- **`/stop config`:** a tabela `stop_config` guarda um JSON por servidor;
  `stop.config` completa com os padrões e descarta valores fora das opções
  (menos de 5 categorias válidas volta para as 12). Altera quem tem
  "Gerenciar servidor" ou é dono da Galateia; o resto vê o painel sem
  controles. O baralho de letras é separado por servidor e por "letras
  difíceis", para trocar a opção não misturar baralhos.
- **Corrigir grafia:** botão da revisão, só para as dúvidas do próprio autor
  (no máximo 5, cabe num formulário). A forma nova passa de novo por
  `corrigir`: se a CALLIOPE conhece, vira acerto; se não começa com a letra, é
  ignorada. A revisão é redesenhada (menus novos, votos mantidos na rodada).
  Por isso a revisão agora também aparece para quem joga sozinho, quando há
  dúvida.
- **Base da CALLIOPE:** sozinho, a dúvida vale ponto, mas `aceitar` só é
  chamado com outro jogador aprovando; a primeira simulação mandava qualquer
  palavra inventada para a base.

## Stop em grupo (2026-12-04, 0.7.0)

Código em `eris/core/stop.py` (regras puras no topo, testadas em
`testes/testar_stop.py`; formulário, menus e condução da rodada embaixo) e
`eris/integrations/calliope.py`. Registrado só no papel "principal", porque o
ranking fica no `eris.db` (tabela `stop_pontos`, uma linha por servidor,
semana ISO e jogador).

- **Funciona sozinho.** Regra do usuário: cada projeto roda sem os outros, e o
  vínculo é um extra. O ERIS sorteia a letra (baralho por servidor, sem K, W,
  X, Y, Q e Z) e as categorias por conta própria e nunca sobe a CALLIOPE. Ele
  consulta `/api/saude` com 1 s de espera; sem resposta, corrige só pela letra
  e deixa o resto para o voto.
- **Contrato com a CALLIOPE** (combinado com a sessão dela em 2026-12-04):
  `GET /api/palavras/validar` devolve `motivo` (ok, letra ou desconhecida) e
  `forma` sempre (a grafia da base com "ok"); `GET /api/palavras/exemplos` vem
  em ordem aleatória; `POST /api/palavras/aceitar` ensina a palavra aprovada
  no voto. Os ids das 12 categorias são os mesmos dos dois lados. Falha numa
  chamada no meio da rodada vale como "ok".
- **Cinco categorias por rodada:** o formulário (modal) do Discord aceita no
  máximo cinco campos.
- **Voto:** decide a maioria dos outros jogadores; o autor não vota na própria
  resposta. Resposta válida só cai com mais da metade recusando (empate
  mantém); dúvida só entra com mais da metade aceitando. Jogando sozinho, não
  há revisão e a dúvida vale. Cada menu mostra no máximo 25 respostas (teto do
  Discord).
- **Repetidas** comparam a `forma` sem acento, maiúscula nem espaço extra.
- A rodada vive só na memória: reiniciar o ERIS no meio perde a rodada.

## Perguntas de confirmação do THOTH (2026-11-14, 0.6.0)

Mesmo desenho da aprovação de respostas: o ERIS só desenha os botões e repassa a escolha; quem decide o que perguntar e quando é o THOTH, e quem entrega é a GAIA. `BotaoPerguntaThoth` (`thothp:<id>:<índice>`, até 5 opções numa fileira) é registrado com `add_dynamic_items` junto do `BotaoThoth`. Os rótulos ficam em `data/thoth_perguntas.json` (podados em 7 dias) para a mensagem ser redesenhada com os botões desligados depois da resposta, mesmo após um reinício.

## Aprovação de respostas do THOTH (2026-11-13, 0.5.0)

O THOTH sugere respostas para conversas do WhatsApp; a GAIA decide quando
avisar e o ERIS só entrega a DM e repassa o clique. Fluxo:

1. A GAIA chama `POST /notificar_donos_com_botoes` (porta 8772) com
   `donos_ids`, `texto` (a mensagem pronta) e `rascunho` (`id` hexadecimal de 6
   a 32 caracteres e `texto` sugerido). Corpo inválido devolve 400, bot
   desconectado 503 e nenhuma DM entregue 502, sempre com `{"ok": false,
   "erro": ...}`; deu certo, `{"ok": true}`.
2. A rota guarda `id -> texto` em `data/thoth_rascunhos.json` (gravação
   atômica de `eris/persistencia.py`, poda de 7 dias a cada gravação) e manda a
   DM por `mensagens.notificar_donos_com_view`. Texto acima de 2.000
   caracteres sai em mais de uma mensagem e os botões vão só na última.
3. `thoth.BotaoThoth` é um `discord.ui.DynamicItem` com `custom_id`
   `thoth:<enviar|editar|descartar>:<id>`, registrado com
   `client.add_dynamic_items` no papel "principal" (as DMs saem dele). Só dono
   (`seguranca.eh_dono`) passa; os outros recebem uma resposta ephemeral.
4. "Enviar" e "Descartar" chamam `gaia_webhook.pedir_acao_thoth` numa thread.
   "Editar" abre um modal com o texto guardado (até 4.000 caracteres) e envia
   o texto editado. A rota `/eris/thoth_acao` espera até 90 s do lado da GAIA
   (o envio pelo WhatsApp leva até 60 s), 120 s do lado do ERIS.
5. Com `ok`, a DM é editada: botões desabilitados e uma linha de status no fim
   (o texto é encurtado se a soma passar de 2.000 caracteres), e o rascunho sai
   do JSON. Sem `ok` ou com a GAIA fora do ar, só um aviso ephemeral, para o
   dono tentar de novo.

## Sem ícone próprio quando a GAIA liga (2026-11-12, 0.4.0)

Pedido do usuário ("pq so a eris tem icone na bandeja?"): a ERIS era o único
satélite com ícone na área de notificação. O ícone nasceu em 2026-08-30,
quando a ERIS só subia pelo `iniciar_eris.bat` e não havia outro jeito de ver
que estava de pé, abrir os logs ou fechar sem terminal. Desde a GAIA 0.28.0
(2026-11-12) a GAIA liga e desliga cada papel pelo menu da bandeja dela
(`integrations/eris_app.py`), então o ícone virou controle duplicado.

`eris_app.iniciar` da GAIA põe `ERIS_SEM_ICONE_BANDEJA=1` no ambiente; o
watchdog repassa ao bot, e `tray.iniciar` pula o ícone (o listener de
controle remoto do papel música continua). Sem a variável, ligada pelo
`.bat`/`.vbs`, o ícone continua igual, porque aí ele é o único controle e a
única forma de ver os logs com a GAIA fechada.

## Melhorias da análise de 2026-11-12 (0.3.0)

- **Timeout por rota no webhook reverso** (`gaia_webhook.TIMEOUT_POR_ROTA`):
  espera da GAIA (`iris_bridge.py`) + 30 s de folga. O `/eris/comando` usava
  30 s contra 60 s do lado de lá, a terceira vez do mesmo erro (voz em
  2026-08-25, texto com imagem em 2026-10-02). Um teste garante que nenhuma
  rota da tabela fica abaixo da espera da GAIA; mudou lá, muda aqui.
- **Ponte HTTP com threads e erro em JSON**: `ThreadingHTTPServer` (um
  `/exportar` longo travava as notificações) e todo handler devolve 504 quando
  o loop do bot não responde em 30 s, 500 nos outros erros. `/status` passou
  a usar `client.is_ready()`, que reflete queda do gateway.
- **Modo Música**: `data/` por caminho absoluto (`config.PASTA_DADOS`) e
  gravação atômica (`eris/persistencia.py`: `.tmp` + `os.replace`).
- **Botões de "Tocando agora" persistentes**: `musica.BotaoMusica` é um
  `discord.ui.DynamicItem` com `custom_id` `eris_musica:<ação>:<guild>`,
  registrado com `client.add_dynamic_items` no papel "musica". Artista e
  título não cabem no `custom_id` (100 caracteres), então ficam em
  `data/musica_anuncios.json` pelo ID da mensagem (últimos 500). A lógica de
  cada botão continua em `_ControlesMusica`, sem mudança de comportamento.
- **Colecionador fora do `bot.py`**: modais, views e slash commands do PANDORA
  foram para `eris/comandos_pandora.py` (`registrar(tree)`); o `bot.py` caiu de
  2.079 para cerca de 930 linhas. Removidos sem efeito visível: os 17
  subcomandos de `pandora_admin_legacy` (nunca registrados) e
  `_ViewFerramentasAdminPandora` (sem uso).
- **PANDORA importado por papel** (`bot._carregar_pandora`): o "principal"
  exige o PANDORA; o "musica" só usa o auto-colecionador e sobe sem ele se o
  import falhar.
- **Menos SQLite por mensagem**: `db.ids_donos_ativos` e
  `db.obter_config_roteamento` ficam em cache, esvaziado por toda função de
  gravação do próprio `db.py` (todas as escritas passam por ele, no mesmo
  processo). O rate limit de `seguranca.py` poda remetentes inativos.
- **Logs**: DEBUG do `voice_recv` só com `ERIS_DEBUG_VOICE_RECV=1`; diários
  `logs/AAAA-MM-DD.log` com mais de 30 dias são apagados no boot.
- **Máscara de token**: aceita o formato atual de token de bot (24 a 28 . 6 .
  27 a 40), antes mascarado pela metade.
- **Testes**: `python -m pytest` na raiz (pytest no grupo `dev`), 31 testes em
  `testes/testar_*.py`.

## Voz na call: bloqueio DAVE e fork do voice_recv (2026-08-25)

Movido do `TODO.md` em 2026-11-12 (o TODO guarda só pendências; o critério de
retirada do fork continua lá).

**Status: CONFIRMADO funcionando numa call real (2026-08-25) - "agora eu a
escutei".** Fica registrado abaixo o histórico completo do diagnóstico
(3 causas raiz distintas, cada uma mascarando a próxima) - útil se algo
similar quebrar de novo. A dependência do fork ainda precisa ser commitada
(ver final desta seção).

Validado em 2026-08-25 com uma call real: `/conversar entrar` conecta,
ativa a escuta (`VoiceRecvClient.listen`), e pacotes RTP CHEGAM de
verdade (confirmado com `discord.ext.voice_recv` em DEBUG) - mas o Opus
decoder falhava com `discord.opus.OpusError: corrupted stream` em todo
pacote. Causa raiz: desde março de 2026, o Discord tornou obrigatória a
criptografia ponta a ponta (protocolo **DAVE**) pra TODA call de voz/vídeo
fora de Stage Channel, sem opção de desligar (nem por conta, nem por
servidor - [confirmado oficialmente](https://support.discord.com/hc/en-us/articles/38749827197591-A-V-E2EE-Enforcement-for-Non-Stage-Voice-Calls)).
O `discord.py` 2.7 já suporta DAVE no cliente de voz PRINCIPAL via o
pacote `davey` (já vem instalado como dependência - envio de áudio pela
call funciona normal), mas o `discord-ext-voice-recv` original (biblioteca
de terceiro pra RECEBER áudio, ver `eris/core/voz_call.py`) tem seu
PRÓPRIO decodificador de pacote separado que nunca foi atualizado pra
entender DAVE - só desencripta a camada RTP
(`aead_xchacha20_poly1305_rtpsize`, que funciona), mas o áudio Opus por
dentro continua criptografado pela camada DAVE (MLS), então virava lixo
pro decoder.

🔥 **Atualização 2026-08-25 (mesmo dia)**: o usuário achou uma PR real da
comunidade que resolve exatamente isso -
[`imayhaveborkedit/discord-ext-voice-recv#54`](https://github.com/imayhaveborkedit/discord-ext-voice-recv/pull/54)
("Added support for DAVE decryption in opus.py"), aberta desde 07/03/2026,
ainda não mesclada upstream (repo original sem commit desde 18/06/2025,
efetivamente sem manutenção desde a imposição do DAVE). Múltiplos usuários
confirmaram nos comentários que resolve o `OpusError: corrupted stream`,
inclusive alguém especificamente no discord.py 2.7.1 (nossa versão exata).
Adotado inicialmente via o fork de terceiro `jstewart0788/discord-ext-voice-recv-dave`
(MIT), que carrega a PR #54 + 1 commit de hardening próprio (except mais
estrito, logs separados de "SSRC sem membro" vs "falha de decrypt DAVE") -
auditado linha por linha antes de instalar (diff pequeno, +26/-4 nos
arquivos originais). Delega a decriptação de verdade pro `davey` oficial
do Discord (nunca reimplementa criptografia própria) - a API do `davey`
0.1.6 já instalado bate exatamente com o que o patch espera
(`MediaType.audio`/`.video`, `DaveSession`).

🔥 **Fork movido pra conta própria (mesmo dia)** - pedido do usuário:
"e ele pode deixar privado ou algo assim e parar de funcionar p nos?".
Depender do fork de uma conta de terceiro é risco de cadeia de
suprimentos de verdade (repo pode sumir/virar privado, `uv sync` do zero
simplesmente falha) - resolvido com um fork DESSE fork pra dentro da
própria conta
([`Gabrieljsa21/discord-ext-voice-recv-dave`](https://github.com/Gabrieljsa21/discord-ext-voice-recv-dave),
via `gh repo fork`, preservando histórico/atribuição). Instalado em
`pyproject.toml`, fixado por commit SHA
(`78fcb434a3484f2abf54cf89e80e86b651e5c28d`, não branch - branch pode
sofrer force-push, SHA é imutável). Caminho de import não mudou
(`discord.ext.voice_recv`) - nenhum código nosso precisou mudar, só a
dependência.

**Ressalvas conhecidas** (ver comentários da PR #54, lidos na íntegra
antes de adotar): um bug de câmera ligada foi corrigido numa revisão
posterior (payload não-áudio causava `member is None`); um usuário relatou
`OpusError: corrupted stream` residual numa revisão intermediária, mas
confirmou que a decriptação em si funcionava; existe um erro ocasional
`DecryptionFailed(UnencryptedWhenPassthroughDisabled)` tratável por
re-escutar; e um bug NÃO resolvido de quem entra pelo Discord Web no
Safari/iPhone não ser ouvido corretamente (edge case raro, sem
reprodução/fix ainda).

🔥 **Validado numa call real (2026-08-25) - 2 causas raiz ADICIONAIS
encontradas depois do fix acima**, cada uma mascarando a seguinte (áudio
chegava e era processado certo em cada etapa, só a etapa seguinte falhava
em silêncio):
1. **Reprodução "concluída sem erro" mas inaudível** - não era DAVE no
   envio (`can_encrypt=True`/`dave_session.ready=True` confirmados em todo
   teste, log de diagnóstico dedicado). Causa raiz de verdade:
   `sintetizar_frase` (`Project G.A.I.A/assistant/core/voice/tts.py`)
   sempre devolveu caminho RELATIVO do áudio - resolvia contra o cwd do
   ERIS, não da GAIA, desde a extração pra processos separados. FFmpeg
   falhava em achar o arquivo EM SILÊNCIO (discord.py não propaga isso
   como exceção). Corrigido do lado da GAIA com `os.path.abspath()` (mesmo
   bug também achado e corrigido na tag `<PRINT>`).
2. **Sob carga pesada (Groq esgotando várias contas em sequência), o turno
   às vezes não gerava resposta nenhuma** - `TIMEOUT_TURNO_VOZ_SEGUNDOS`
   aqui (60s) era menor que o timeout do lado da GAIA pro mesmo turno
   (90s, `integrations/iris_bridge.py`) - o ERIS desistia e fechava a
   conexão ANTES da GAIA terminar de responder, e a resposta certa (já
   gerada) se perdia num `ConnectionAbortedError` ao tentar escrever no
   socket já fechado. Corrigido subindo pra 120s
   (`eris/integrations/gaia_webhook.py`).

**Existe uma 2ª PR concorrente**, [#56](https://github.com/imayhaveborkedit/discord-ext-voice-recv/pull/56),
mais abrangente (trata vídeo/screenshare/SSRC desconhecido) mas o próprio
autor admite "não é uma implementação completa da máquina de estados
DAVE/MLS ainda" - não adotada por ora, PR #54 é mais enxuta e testada por
mais gente na nossa versão exata do discord.py. Reavaliar se a #54 não se
provar estável.

**Quando retirar este fork** (mesmo critério do `FORK_RATIONALE.md` dele):
upstream mesclar a PR #54 (ou equivalente) e lançar uma release, OU o
`py-cord` ganhar suporte de recepção DAVE no core (acompanhado, mas não
adotado - o suporte a DAVE dele hoje também é só pro lado de envio,
confirmado direto no changelog e no código-fonte).

**Se a correção acima não se provar estável na prática, caminhos
alternativos:**
1. Tentar a PR #56 (mais abrangente, menos madura).
2. Implementar a decriptação DAVE por conta própria, hookando o pacote
   `davey` direto no pipeline de recepção - trabalho real de integração
   de criptografia, não trivial (mas o patch da PR #54 já mostra que o
   caminho funciona).
3. Aceitar a limitação por enquanto - Intérprete/Tutora/Modo Conversa por
   voz numa call ficam bloqueados (a Gala pode ENTRAR e FALAR na call
   normalmente, só não consegue OUVIR ninguém).

## Dependências fora do comum

Movido dos comentários do `pyproject.toml` em 2026-11-12, sem mudança de conteúdo.

### `pandora` por caminho local

🔥 `pandora` (2026-08-29) - Colecionador (gacha estilo Mudae) EXTRAÍDO pra
`../Project-PANDORA` (biblioteca Python local, não satélite HTTP - decisão
explícita: todo clique de roll/claim/troca cai no orçamento de 3s do
Discord, um satélite HTTP colocaria uma chamada de rede em cima de CADA
clique, risco real de regredir os 2 bugs de timeout já corrigidos no
Colecionador antes da extração). Dependência de PATH local (`tool.uv.
sources` abaixo, editável) - não publicada no PyPI, só existe nesta
máquina/ecossistema.

### yt-dlp, libopus e o fork do voice_recv

🔥 yt-dlp (2026-08-25, Modo Música - substitui o Jockie Music, pedido do
usuário) - busca/extração de áudio streamável do YouTube pra tocar na call
(eris/core/musica.py). Não usa cookie/login por padrão (client "android" do
extractor, que historicamente não exige o proof-of-origin token que o
client "web" passou a exigir desde 2024) - ver docs/ARQUITETURA.md pra
fallback via YOUTUBE_COOKIES_FILE se isso parar de funcionar no futuro.

🔥 discord-ext-voice-recv-dave/PyNaCl/numpy (2026-08-25) - recepção de áudio de
voz pro Modo Intérprete/Tutora/Conversa (ver eris/core/voz_captura.py, eris/core/
vad.py). libopus não precisa ser INSTALADO à parte no Windows - discord.py já
embute o DLL (`discord/bin/libopus-0.x64.dll`) - mas precisa ser CARREGADO
explicitamente em runtime (`discord.opus._load_default()`, ver
eris/bot.py::iniciar_bot) - a lib NÃO faz isso sozinha no import (achado real
2026-08-25: sem essa chamada, a call conecta normal mas não ouve nem fala nada,
em silêncio). Também precisa do ffmpeg (conversão de voz nativa, já usado por
eris/core/voz_nativa.py) pra tocar o áudio sintetizado na call.

**Memória fixa (0.13.1).** O processo ocupava uns 290 MB privados, e quase
tudo vinha de dois imports feitos na partida:

- **numpy (~170 MB):** só o `vad.py` usava, para o RMS. O OpenBLAS do numpy
  reserva buffers para cada núcleo da CPU já no import. O RMS passou para
  `audioop.rms(pcm, 2)` da biblioteca padrão: mesma escala (int16 sem
  normalizar), então o `LIMIAR_RMS = 500` não mudou; o valor sai truncado
  para inteiro (teste em `testes/testar_vad.py`). O `audioop` some no
  Python 3.13; o discord.py também depende dele, então a troca de versão do
  Python já exigiria o pacote `audioop-lts` de qualquer forma. O numpy
  continua declarado nas dependências, e o `main.py` fixa
  `OPENBLAS_NUM_THREADS=1` antes de qualquer import, para o caso de algo
  ainda carregá-lo.
- **yt-dlp (~22 MB):** importado dentro de `musica._buscar_no_youtube`, a
  única função que o usa; o custo só aparece na primeira busca de música.
- **Cache de mensagens:** `discord.Client(max_messages=100)` em vez do
  padrão de 1000. Nada no ERIS lê o cache: reação chega por
  `on_raw_reaction_add` e a moderação usa `fetch_message`.

Medida com `import eris.bot, eris.tray, eris.api_bridge` num processo novo:
217 MB privados antes, 44 MB depois.

🔥 `discord-ext-voice-recv-dave` (2026-08-25, achado real) - o
`discord-ext-voice-recv` original está SEM commit desde 2025-06-18,
efetivamente sem manutenção desde a imposição do DAVE em 2026-03-02 pelo
Discord (toda call de voz sem suporte a DAVE cai com erro 4017). O original
decripta certo a camada RTP, mas o Opus por dentro continua criptografado
pela camada DAVE (MLS) - vira "OpusError: corrupted stream" em todo pacote
(bug real, ver docs/CORRECOES.md da GAIA). Existe uma correção real da
comunidade pra isso - PR #54 (`imayhaveborkedit/discord-ext-voice-recv#54`,
https://github.com/imayhaveborkedit/discord-ext-voice-recv/pull/54, ainda
aberta, NÃO mesclada upstream) - delega a decriptação de verdade pro
`davey` oficial do Discord (binding Python de `libdave`), nunca reimplementa
criptografia própria. VALIDADA numa call real (2026-08-25 - "agora eu a
escutei", ver docs/TODO.md).

🔥 FORK PRÓPRIO, não de terceiro (2026-08-25, pedido do usuário: "e ele
pode deixar privado ou algo assim e parar de funcionar p nos?") - a PR #54
tinha sido empacotada por um terceiro (`jstewart0788/discord-ext-voice-recv-dave`,
MIT, carregando a PR #54 + 1 commit de hardening próprio - except mais
estrito, logs separados de "SSRC sem membro" vs "falha de decrypt DAVE").
Depender do fork de uma conta que a gente não controla é risco de cadeia de
suprimentos de verdade (repo pode sumir/virar privado/ser apagado, e um
`uv sync` do zero simplesmente falha) - resolvido fazendo um fork DESSE
fork pra dentro da própria conta (`Gabrieljsa21/discord-ext-voice-recv-dave`,
github.com/Gabrieljsa21/discord-ext-voice-recv-dave), preservando histórico/
atribuição. Caminho de import continua `discord.ext.voice_recv` (inalterado)
- nenhum código nosso precisou mudar, só a dependência. FIXADO por commit
SHA (não branch - branch pode sofrer force-push, SHA é imutável).

Retirar este fork quando UM dos dois acontecer: (1) upstream mesclar a PR
#54 (ou equivalente) e lançar uma release - trocar pro
`imayhaveborkedit/discord-ext-voice-recv` oficial de novo; ou (2) o
`py-cord` ganhar suporte de recepção DAVE no core (acompanhado, mas ainda
não - o suporte a DAVE dele hoje também é só pro lado de envio).

## Pendências

- Nenhuma validação contra um servidor/bot Discord real ainda foi feita pro
  resto do ERIS (moderação/exportação/texto) - ver README.md, "Estado da
  extração". Voz por call (Conversa/Intérprete/Tutora) JÁ foi validada com
  sucesso em 2026-08-25 (ver "Voz na call: bloqueio DAVE e fork do voice_recv") - Modo
  Música ainda não (playback numa call real, ver TODO.md).
- **Colecionador de Personagens** - EXTRAÍDO pro [Project PANDORA](../../Project-PANDORA)
  (2026-08-29, ver seção acima) - pendências de validação do cutover em si
  (testar cada fluxo ao vivo depois da mudança de repositório) ficam
  registradas no `TODO.md` do PANDORA, não mais aqui.

## Segurança (0.14.2)

Escutar em `127.0.0.1` não basta: uma página qualquer aberta no navegador do PC também alcança a porta. O componente `guarda-local` (`eris/guarda_local.py`, fonte na GAIA) confere cada pedido antes da rota: `Host` tem de ser `127.0.0.1`, `localhost` ou `[::1]`; `Origin`, quando vem, tem de ser a própria página; e `Sec-Fetch-Site` de outra origem é recusado. Programa local não manda esses dois últimos e passa. Resposta da recusa: 403 com JSON. A busca de música tem a mesma lógica: `core/musica.py::_alvo_da_busca` só passa ao yt-dlp endereço de `_HOSTS_YOUTUBE`, porque ele baixaria qualquer URL, inclusive as da rede de casa.

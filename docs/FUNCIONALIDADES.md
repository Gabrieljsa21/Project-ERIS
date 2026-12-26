# Funcionalidades do ERIS

Estado atual do que o bot faz, conferido no código (`eris/bot.py`, `eris/api_bridge.py`; os comandos do Colecionador vêm de `pandora/comandos.py`). O histórico fica no `CHANGELOG.md`.

O ERIS roda em duas instâncias. A `principal` cuida de tudo, menos música. A `musica` é um bot Discord próprio, só com `/musica`, `/musica_admin` e `/caos`.

## Quem pode usar

- Moderação, exportação, voz e os comandos da GAIA são só para donos. Quem não é dono recebe uma resposta privada negando o uso.
- `/stop`, o Colecionador e a música são abertos a qualquer membro. `/stop config`, `/musica_admin` e `/pandora_admin` pedem permissão de administrador do servidor.
- Os donos ficam no `data/eris.db` e a GAIA os edita pela API.

## Conversa por texto (instância principal)

- Responde a DMs e a menções, conforme o roteamento configurado (responder em servidor, só menções, usuário-alvo, servidores desativados). Quem decide o texto é a GAIA.
- Mensagens muito rápidas de quem não é dono recebem um aviso de limite e são ignoradas.
- Se a GAIA estiver desligada, o bot avisa que só executa moderação e exportação.
- Menção do dono com frase de entrada ou saída de call (Intérprete, conversa ou sair) aciona a voz sem depender do roteamento.

## Moderação (só donos)

- `/moderacao`: `kick`, `ban`, `desbanir`, `timeout`, `remover_timeout`, `advertir` (avisa o membro por DM, se possível).
- `/mensagem`: `fixar`, `desfixar`, `deletar`, `modolento`, `limpar` (apaga as últimas mensagens do canal e pede confirmação).
- `/canal`: `bloquear`, `desbloquear`, `criar`, `renomear`, `arquivar` (move para a categoria de arquivados e bloqueia envio).
- `/cargo`: `atribuir`, `remover`.
- `/exportar`: grava o histórico de um canal em JSON em `data/exportacoes_discord/`.
  `de` e `ate` limitam o período (dia/mês/ano, os dois dias incluídos) e `anexos`
  baixa os arquivos para uma pasta ao lado do JSON.

## Comandos que a GAIA define (só donos)

O ERIS registra um slash nativo para cada comando de ação que a GAIA expõe e encaminha a execução a ela. A lista vem da GAIA a cada boot. Se a GAIA estiver desligada, a resposta é um aviso para tentar de novo depois.

`/ideia` pede à GAIA uma ideia nova de animação ou reação e responde em público.

## Voz (só donos, instância principal)

- `/conversar entrar` e `sair`: bate-papo comum por voz na call do autor.
- `/interprete entrar` e `sair`: tradução de voz ao vivo.
- `/tutora entrar` e `sair`: prática de idioma por voz, com sessão de texto já iniciada.
- A Gala sai sozinha quando a call fica sem humanos.
- Transcrição, tradução, resposta e síntese ficam com a GAIA.

## Música (instância música)

- `/musica tocar`: toca ou enfileira uma busca do YouTube; vazio toca as músicas aprovadas de quem pediu.
- `/musica pular`, `pausar`, `continuar`, `parar`: só quem iniciou a sessão.
- `/musica fila`: mostra o que toca e a fila.
- `/musica aprovadas` e `desaprovadas`: listas paginadas, com opção de trocar o voto.
- `/musica dj_automatico`: liga ou desliga a continuação automática quando a fila acaba.
- `/caos`: a Gala entra na call e toca sozinha, sem referência.
- `/musica_admin canal` e `ver`: restringem `/musica` e `/caos` a um canal de texto do servidor.
- A mensagem de "Tocando agora" tem botões de pausar e retomar, pular, aprovar, desaprovar, tocar de novo e fila. Eles continuam funcionando depois de um reinício. Desaprovar já pula a faixa.
- Ao reiniciar, a instância retoma a música que estava tocando.

## Stop em grupo (instância principal)

- `/stop jogar`: abre uma rodada no canal, com tempo opcional de 30 a 300 segundos.
- `/stop config`: tempo, revisão, letras e categorias do servidor (só administradores alteram).
- `/stop ranking`: ranking da semana no servidor.
- Cada rodada usa até cinco categorias sorteadas entre as ativas. Os jogadores respondem por formulário. A revisão é por voto do grupo.
- Com a CALLIOPE no ar, ela corrige as respostas pela base de palavras. Sem ela, vale o voto.

## Colecionador de personagens (PANDORA, instância principal)

- Rolls: `/wa`, `/ha`, `/ma` (feminino, masculino, qualquer gênero); reivindicação por reação.
- Painel e consulta: `/pandora`, `/colecao`, `/carteira`, `/personagem`, `/populares`, `/colecao_disponiveis`, `/ranking`.
- Gestão: `/divorciar`, `/favoritar`, `/merge`, `/party` (`ver`, `definir`, `remover`, `limpar`), `/wishlist` (`adicionar`, `remover`, `listar`).
- Economia: `/loja` (`ver`, `comprar`, `garantir`, `upgrade`, `upgrade_claims`) e `/trocar propor`.
- `/pandora_admin`: painel de administração, só para administradores.
- Eventos de World Boss, batalhas PvP, auto-coleta e sincronização do catálogo rodam sozinhos.

## DMs para os donos

- Aprovação de respostas de WhatsApp sugeridas pelo THOTH: a DM traz os botões Enviar, Editar (abre o texto preenchido) e Descartar. A decisão volta para a GAIA, que envia ou descarta.
- Perguntas de confirmação do cofre do THOTH, por DM.
- Mensagens com etiqueta: podem ser apagadas depois em bloco. A etiqueta vale só até reiniciar o ERIS.

## API local (porta 8772, instância principal)

Consumida pela GAIA. O contrato completo fica em `docs/ARQUITETURA.md`.

- Leitura: `/status`, `/donos`, `/config_roteamento`, `/guilds`, `/auditoria`, `/emojis_aplicacao`, `/perfil/<id>`, `/stop_config/<id>`, `/colecao_config/<id>`.
- Escrita: donos, roteamento, servidor desativado, configurações do Stop e do Colecionador.
- Envio: `/notificar_donos`, `/notificar_donos_com_botoes`, `/notificar_donos_pergunta`, `/apagar_etiqueta`, `/notificar_canal`, `/notificar_canal_categoria`, `/testar_canal_categoria`, `/enviar_arquivo`, `/enviar_audio_voz`, `/exportar`.

## Bandeja e reinício

- A instância principal mostra um ícone na bandeja com ver logs, reiniciar e encerrar as duas instâncias. Ligado pela GAIA, o ícone não aparece e o controle fica no menu dela.
- Um watchdog reinicia o bot após falhas, grava o motivo de cada saída e respeita o pedido de fechar.

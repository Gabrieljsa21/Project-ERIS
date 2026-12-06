# -*- coding: utf-8 -*-
"""Quiz em grupo no Discord (2026-12-06, 0.13.0).

`/quiz jogar` faz N perguntas de múltipla escolha no canal. Cada pergunta
fica aberta por `SEGUNDOS_PERGUNTA` (ou até todos os que já jogaram
responderem) e vale 10 pontos, mais 5 para quem acertou primeiro. Cada um
responde uma vez por pergunta, em privado, pelos botões A a D.

De onde vêm as perguntas:
- anime, Pokémon e jogos: `quiz_perguntas.json`, base curada no repositório
  (sem depender de ninguém, regra "o projeto roda sozinho");
- palavras: montadas na hora com a CALLIOPE ("Qual destes é uma fruta com
  B?"), com as erradas tiradas de outras categorias da mesma letra e
  conferidas por `validar` para nenhuma ser certa também. Sem a CALLIOPE, o
  tema Palavras fica fora.

Os pontos somam no ranking semanal do quiz (`db.somar_pontos_quiz`), à
parte do ranking do Stop."""
import asyncio
import functools
import json
import os
import random
import time

import discord

from eris import db
from eris.core import stop
from eris.integrations import calliope

SEGUNDOS_PERGUNTA = 20
PAUSA_ENTRE_PERGUNTAS = 3
PONTOS_ACERTO = 10
BONUS_PRIMEIRO = 5
LETRAS_OPCOES = "ABCD"
TEMAS = {"anime": "Anime", "pokemon": "Pokémon", "jogos": "Jogos", "palavras": "Palavras"}
# Como cada categoria padrão do Stop entra na pergunta de palavras.
NA_PERGUNTA = {
    "nome": "um nome de pessoa", "cep": "uma cidade, estado ou país", "animal": "um animal",
    "fruta": "uma fruta", "cor": "uma cor", "marca": "uma marca", "objeto": "um objeto",
    "profissao": "uma profissão", "comida": "uma comida", "filme_serie": "um filme ou série",
    "parte_do_corpo": "uma parte do corpo", "time": "um time",
}
_ARQUIVO = os.path.join(os.path.dirname(__file__), "quiz_perguntas.json")

_quizzes = {}  # canal_id -> Quiz em andamento (None enquanto abre)


# --------------------------------------------------------------------------
# Perguntas (sem Discord, testáveis)
# --------------------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def base():
    """{tema: [(pergunta, certa, [erradas])]} do JSON curado."""
    with open(_ARQUIVO, encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    return {tema: [(p, c, list(e)) for p, c, e in itens] for tema, itens in dados.items()}


def montar(pergunta, certa, erradas, tema, rng=random):
    """Embaralha as alternativas: {"tema", "pergunta", "opcoes", "certa" (índice)}."""
    opcoes = [certa] + list(erradas)[:len(LETRAS_OPCOES) - 1]
    rng.shuffle(opcoes)
    return {"tema": tema, "pergunta": pergunta, "opcoes": opcoes, "certa": opcoes.index(certa)}


def sortear_curadas(temas, quantidade, rng=random):
    """`quantidade` perguntas sem repetir, misturando os `temas` pedidos."""
    disponiveis = [(tema, item) for tema in temas for item in base().get(tema, [])]
    escolhidas = rng.sample(disponiveis, min(quantidade, len(disponiveis)))
    return [montar(p, c, e, tema, rng) for tema, (p, c, e) in escolhidas]


def pergunta_de_palavra(exemplos, validar, rng=random):
    """Uma pergunta de vocabulário com a CALLIOPE, ou None se não der para
    montar. `exemplos(letra, categoria, n)` e `validar(palavra, letra,
    categoria)` são as funções do cliente (trocadas nos testes)."""
    categorias = list(NA_PERGUNTA)
    for _tentativa in range(4):
        letra = rng.choice(stop.LETRAS)
        alvo, *outras = rng.sample(categorias, len(categorias))
        certas = exemplos(letra, alvo, 5) or []
        if not certas:
            continue
        certa = rng.choice(certas)
        erradas = []
        for categoria in outras:
            for palavra in exemplos(letra, categoria, 3) or []:
                if stop.normalizar(palavra) in {stop.normalizar(x) for x in erradas + [certa]}:
                    continue
                resultado = validar(palavra, letra, alvo)
                if resultado is None or resultado.get("motivo") == "ok":
                    continue  # sem conferência, ou também vale: não serve de errada
                erradas.append(palavra)
                break
            if len(erradas) == len(LETRAS_OPCOES) - 1:
                return montar(f"Qual destes é {NA_PERGUNTA[alvo]} com a letra {letra}?", certa, erradas,
                              "palavras", rng)
    return None


def pontuar(certa, respostas):
    """`respostas`: {jogador_id: indice}, na ordem em que chegaram. Devolve
    {jogador_id: pontos} de quem acertou; o primeiro a acertar leva o bônus."""
    acertos = [j for j, indice in respostas.items() if indice == certa]
    pontos = {j: PONTOS_ACERTO for j in acertos}
    if acertos:
        pontos[acertos[0]] += BONUS_PRIMEIRO
    return pontos


# --------------------------------------------------------------------------
# Quiz no Discord
# --------------------------------------------------------------------------

class Quiz:
    def __init__(self, guild_id, canal, perguntas, tema, quantidade):
        self.guild_id = guild_id
        self.canal = canal
        self.perguntas = perguntas
        self.tema = tema
        self.quantidade = quantidade
        self.total = len(perguntas)  # cresce com as perguntas que a CALLIOPE ainda vai montar
        self.produtor = None  # tarefa que monta as perguntas de palavras durante o jogo
        self.atual = 0
        self.respostas = {}  # jogador_id -> indice da pergunta aberta, em ordem de chegada
        self.aberta = False
        self.todos_responderam = asyncio.Event()
        self.nomes = {}  # jogador_id -> nome
        self.totais = {}  # jogador_id -> pontos
        self.acertos = {}  # jogador_id -> quantas acertou

    def embed_pergunta(self, revelar=False, pontos=None):
        pergunta = self.perguntas[self.atual]
        embed = discord.Embed(title=f"QUIZ · {self.atual + 1}/{self.total} · {TEMAS[pergunta['tema']]}",
                              description=f"**{pergunta['pergunta']}**", color=stop.COR)
        for i, opcao in enumerate(pergunta["opcoes"]):
            marca = ("✅ " if i == pergunta["certa"] else "") if revelar else ""
            embed.add_field(name=f"{marca}{LETRAS_OPCOES[i]}", value=opcao, inline=True)
        if revelar:
            acertaram = ", ".join(f"{self.nomes[j]} (+{p})" for j, p in
                                  sorted((pontos or {}).items(), key=lambda t: -t[1])) or "Ninguém"
            embed.add_field(name="Acertaram", value=acertaram[:1024], inline=False)
        else:
            fim = int(time.time()) + SEGUNDOS_PERGUNTA
            embed.add_field(name="Tempo", value=f"Fecha <t:{fim}:R>", inline=False)
        return embed


class ViewPergunta(discord.ui.View):
    def __init__(self, quiz, revelar=False):
        super().__init__(timeout=60 if revelar else SEGUNDOS_PERGUNTA + 30)
        self.quiz = quiz
        pergunta = quiz.perguntas[quiz.atual]
        for i in range(len(pergunta["opcoes"])):
            if revelar:
                estilo = discord.ButtonStyle.success if i == pergunta["certa"] else discord.ButtonStyle.secondary
            else:
                estilo = discord.ButtonStyle.primary
            botao = discord.ui.Button(label=LETRAS_OPCOES[i], style=estilo, disabled=revelar)
            botao.callback = functools.partial(self.responder, i)
            self.add_item(botao)

    async def responder(self, indice, interaction):
        quiz = self.quiz
        if not quiz.aberta:
            await interaction.response.send_message("Essa pergunta já fechou.", ephemeral=True)
            return
        jogador = interaction.user
        if jogador.id in quiz.respostas:
            await interaction.response.send_message("Você já respondeu esta.", ephemeral=True)
            return
        quiz.respostas[jogador.id] = indice  # o dict guarda a ordem de chegada
        quiz.nomes[jogador.id] = jogador.display_name
        await interaction.response.send_message(f"Resposta {LETRAS_OPCOES[indice]} registrada.", ephemeral=True)
        if quiz.totais and set(quiz.totais) <= set(quiz.respostas):
            quiz.todos_responderam.set()


def embed_resultado(quiz):
    embed = discord.Embed(title="QUIZ · Resultado", color=stop.COR)
    if not quiz.totais:
        embed.description = "Ninguém respondeu."
        return embed
    itens = sorted(((p, quiz.nomes[j], f" · {quiz.acertos.get(j, 0)}/{quiz.atual + 1} acertos")
                    for j, p in quiz.totais.items()), key=lambda t: (-t[0], t[1]))
    embed.description = stop._linhas_classificacao(itens)
    return embed


class ViewResultado(discord.ui.View):
    def __init__(self, quiz):
        super().__init__(timeout=stop.SEGUNDOS_PLACAR)
        self.quiz = quiz

    @discord.ui.button(label="Jogar de novo", style=discord.ButtonStyle.primary)
    async def de_novo(self, interaction, _botao):
        if await iniciar(interaction, self.quiz.quantidade, self.quiz.tema):
            self.stop()
            try:
                await interaction.message.edit(view=None)
            except discord.HTTPException:
                pass


async def _gerar_palavras(quiz, quantidade):
    """Monta as perguntas de palavras durante o jogo: a CALLIOPE leva uns
    2 s por chamada e atende uma de cada vez, então montar todas antes
    deixaria o canal parado. Cada uma entra numa posição sorteada depois
    da pergunta aberta."""
    for _ in range(quantidade):
        pergunta = await asyncio.to_thread(pergunta_de_palavra, calliope.exemplos, calliope.validar)
        if pergunta is None:
            quiz.total -= 1
            continue
        posicao = random.randint(min(quiz.atual + 1, len(quiz.perguntas)), len(quiz.perguntas))
        quiz.perguntas.insert(posicao, pergunta)


async def _proxima_pronta(quiz, indice):
    """Espera a pergunta `indice` ficar pronta, se ainda estiver sendo montada."""
    while len(quiz.perguntas) <= indice and quiz.produtor and not quiz.produtor.done():
        await asyncio.sleep(0.5)
    return len(quiz.perguntas) > indice


async def conduzir(quiz, primeira):
    try:
        mensagem = primeira
        while True:
            try:
                await asyncio.wait_for(quiz.todos_responderam.wait(), timeout=SEGUNDOS_PERGUNTA)
            except asyncio.TimeoutError:
                pass
            quiz.aberta = False
            pontos = pontuar(quiz.perguntas[quiz.atual]["certa"], quiz.respostas)
            for jogador in quiz.respostas:
                quiz.totais[jogador] = quiz.totais.get(jogador, 0) + pontos.get(jogador, 0)
                quiz.acertos[jogador] = quiz.acertos.get(jogador, 0) + (1 if jogador in pontos else 0)
            try:
                await mensagem.edit(embed=quiz.embed_pergunta(revelar=True, pontos=pontos),
                                    view=ViewPergunta(quiz, revelar=True))
            except discord.HTTPException:
                pass
            proxima = quiz.atual + 1
            if proxima >= quiz.total:
                break
            await asyncio.sleep(PAUSA_ENTRE_PERGUNTAS)
            if not await _proxima_pronta(quiz, proxima):
                break
            quiz.atual = proxima
            quiz.respostas = {}
            quiz.todos_responderam.clear()
            quiz.aberta = True
            mensagem = await quiz.canal.send(embed=quiz.embed_pergunta(), view=ViewPergunta(quiz))
        totais = {j: (quiz.nomes[j], p) for j, p in quiz.totais.items()}
        if totais:
            await asyncio.to_thread(db.somar_pontos_quiz, quiz.guild_id, stop.semana_atual(), totais)
        _quizzes.pop(quiz.canal.id, None)
        await quiz.canal.send(embed=embed_resultado(quiz), view=ViewResultado(quiz))
    finally:
        if quiz.produtor and not quiz.produtor.done():
            quiz.produtor.cancel()
        if _quizzes.get(quiz.canal.id) is quiz:
            _quizzes.pop(quiz.canal.id, None)


async def _perguntas(tema, quantidade):
    """(perguntas prontas, quantas de palavras montar durante o jogo, aviso).
    Tudo mistura um quarto de palavras quando a CALLIOPE está no ar."""
    if tema in quiz_curados():
        return sortear_curadas([tema], quantidade), 0, None
    com_calliope = await asyncio.to_thread(calliope.disponivel)
    if tema == "palavras":
        if not com_calliope:
            return [], 0, "O tema Palavras precisa da CALLIOPE ligada."
        primeira = await asyncio.to_thread(pergunta_de_palavra, calliope.exemplos, calliope.validar)
        if primeira is None:
            return [], 0, "A CALLIOPE não montou nenhuma pergunta agora."
        return [primeira], quantidade - 1, None
    de_palavra = quantidade // 4 if com_calliope else 0
    return sortear_curadas(quiz_curados(), quantidade - de_palavra), de_palavra, None


def quiz_curados():
    return list(base())


async def iniciar(interaction, quantidade=10, tema="tudo"):
    """Abre um quiz no canal (de `/quiz jogar` ou do "Jogar de novo"). Devolve True se abriu."""
    if interaction.guild is None:
        await interaction.response.send_message("O quiz é jogado num canal de servidor.", ephemeral=True)
        return False
    canal = interaction.channel
    if canal.id in _quizzes:
        await interaction.response.send_message("Já tem um quiz neste canal.", ephemeral=True)
        return False
    _quizzes[canal.id] = None  # reserva o canal enquanto monta as perguntas
    try:
        await interaction.response.defer(thinking=True)
        perguntas, a_gerar, aviso = await _perguntas(tema, quantidade)
        if not perguntas:
            _quizzes.pop(canal.id, None)
            await interaction.followup.send(aviso or "Sem perguntas para esse tema.")
            return False
        quiz = Quiz(interaction.guild.id, canal, perguntas, tema, quantidade)
        _quizzes[canal.id] = quiz
        if a_gerar:
            quiz.total += a_gerar
            quiz.produtor = asyncio.create_task(_gerar_palavras(quiz, a_gerar))
        quiz.aberta = True
        primeira = await interaction.followup.send(embed=quiz.embed_pergunta(), view=ViewPergunta(quiz), wait=True)
    except Exception:
        _quizzes.pop(canal.id, None)
        raise
    asyncio.create_task(conduzir(quiz, primeira))
    return True


def embed_ranking(guild_id, nome_servidor):
    semana = stop.semana_atual()
    linhas = db.ranking_quiz(guild_id, semana)
    embed = discord.Embed(title="QUIZ · Ranking da semana", color=stop.COR)
    if not linhas:
        embed.description = "Ninguém jogou nesta semana."
    else:
        embed.description = stop._linhas_classificacao(
            [(l["pontos"], l["nome"], f" em {l['rodadas']} quiz") for l in linhas])
    embed.set_footer(text=f"{nome_servidor} · {semana}")
    return embed

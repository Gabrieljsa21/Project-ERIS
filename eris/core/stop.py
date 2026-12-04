# -*- coding: utf-8 -*-
"""Stop (adedanha) em grupo no Discord (2026-12-04).

Fluxo de uma rodada (`/stop jogar`):
1. O ERIS sorteia a letra (baralho próprio por servidor, sem K, W, X, Y, Q e
   Z) e cinco categorias. Cinco porque o formulário do Discord aceita no
   máximo cinco campos.
2. Cada jogador aperta "Responder" e preenche o formulário em privado. Quem
   preencheu tudo pode apertar "Stop" e encerrar antes do tempo.
3. Correção: a resposta precisa começar com a letra. Com a CALLIOPE no ar, a
   base dela corrige; palavra que ela não conhece fica em dúvida. Sem a
   CALLIOPE, toda resposta com a letra certa vale até ser contestada.
4. Revisão (60 s): os jogadores recusam respostas e aprovam as dúvidas por
   dois menus. Vale a maioria dos outros jogadores (o autor não vota na
   própria). Dúvida aprovada entra na base da CALLIOPE.
5. Placar: 10 pontos por resposta única, 5 por repetida (mesma palavra, sem
   olhar acento nem maiúscula), 0 por inválida. Os pontos somam no ranking
   semanal do servidor (`db.somar_pontos_stop`).

A rodada vive só na memória: um reinício no meio perde a rodada em curso."""
import asyncio
import datetime
import random
import time
import unicodedata

import discord

from eris import db
from eris.integrations import calliope

# Mesmos ids da API da CALLIOPE (contrato combinado em 2026-12-04).
CATEGORIAS = {
    "nome": "Nome",
    "cep": "CEP (cidade, estado, país)",
    "animal": "Animal",
    "fruta": "Fruta",
    "cor": "Cor",
    "marca": "Marca",
    "objeto": "Objeto",
    "profissao": "Profissão",
    "comida": "Comida",
    "filme_serie": "Filme ou série",
    "parte_do_corpo": "Parte do corpo",
    "time": "Time",
}
LETRAS = "ABCDEFGHIJLMNOPRSTUV"
CATEGORIAS_POR_RODADA = 5
PONTOS_UNICA = 10
PONTOS_REPETIDA = 5
SEGUNDOS_REVISAO = 60
COR = 0xD4AF37  # dourado da maçã da ERIS

# Estados de uma resposta depois da correção.
VAZIA, LETRA_ERRADA, OK, DUVIDA = "vazia", "letra", "ok", "duvida"

_baralhos = {}  # guild_id -> letras que ainda não saíram
_rodadas = {}  # canal_id -> Rodada em andamento (resposta ou revisão)


# --------------------------------------------------------------------------
# Regras (sem Discord, testáveis)
# --------------------------------------------------------------------------

def normalizar(texto):
    """Minúsculas, sem acento e com espaços simples: "  São  Paulo" -> "sao paulo"."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn")
    return " ".join(sem_acento.lower().split())


def sortear_letra(guild_id, rng=random):
    """Tira uma letra do baralho do servidor; só repete depois de passar por todas."""
    baralho = _baralhos.get(guild_id)
    if not baralho:
        baralho = list(LETRAS)
        rng.shuffle(baralho)
        _baralhos[guild_id] = baralho
    return baralho.pop()


def sortear_categorias(rng=random):
    return rng.sample(list(CATEGORIAS), CATEGORIAS_POR_RODADA)


def corrigir(texto, letra, categoria, validar=None):
    """Devolve (estado, forma). `validar` é `calliope.validar` com a CALLIOPE
    no ar e None sem ela; se a chamada falhar, vale a correção local."""
    texto = " ".join((texto or "").split())
    if not texto:
        return VAZIA, ""
    if not normalizar(texto).startswith(letra.lower()):
        return LETRA_ERRADA, texto
    if validar is None:
        return OK, texto
    resultado = validar(texto, letra, categoria)
    if not resultado:
        return OK, texto
    forma = resultado.get("forma") or texto
    motivo = resultado.get("motivo")
    if motivo == "ok":
        return OK, forma
    if motivo == "letra":
        return LETRA_ERRADA, forma
    return DUVIDA, forma


def decidir(estado, votos, autor_id, jogadores):
    """Uma resposta vale? `votos` é {eleitor_id: True (aceita) / False (recusa)}.
    Decide a maioria dos outros jogadores; sem outros jogadores, a dúvida vale."""
    if estado not in (OK, DUVIDA):
        return False
    eleitores = [j for j in jogadores if j != autor_id]
    if estado == OK:
        recusas = sum(1 for e in eleitores if votos.get(e) is False)
        return recusas * 2 <= len(eleitores)
    if not eleitores:
        return True
    aceites = sum(1 for e in eleitores if votos.get(e) is True)
    return aceites * 2 > len(eleitores)


def pontuar(validas):
    """`validas`: {categoria: {jogador_id: forma}} só com as respostas que
    valem. Devolve {jogador_id: {categoria: pontos}}."""
    pontos = {}
    for categoria, respostas in validas.items():
        contagem = {}
        for forma in respostas.values():
            chave = normalizar(forma)
            contagem[chave] = contagem.get(chave, 0) + 1
        for jogador, forma in respostas.items():
            valor = PONTOS_UNICA if contagem[normalizar(forma)] == 1 else PONTOS_REPETIDA
            pontos.setdefault(jogador, {})[categoria] = valor
    return pontos


def semana_atual(agora=None):
    """Semana ISO do ranking, como "2026-W49"."""
    data = datetime.date.fromtimestamp(agora if agora is not None else time.time())
    ano, semana, _ = data.isocalendar()
    return f"{ano}-W{semana:02d}"


# --------------------------------------------------------------------------
# Rodada no Discord
# --------------------------------------------------------------------------

class Rodada:
    def __init__(self, guild_id, canal, iniciador_id, segundos):
        self.guild_id = guild_id
        self.canal = canal
        self.iniciador_id = iniciador_id
        self.letra = sortear_letra(guild_id)
        self.categorias = sortear_categorias()
        self.fim = int(time.time()) + segundos
        self.segundos = segundos
        self.aberta = True
        self.encerrar = asyncio.Event()
        self.nomes = {}  # jogador_id -> nome de exibição
        self.respostas = {}  # jogador_id -> {categoria: texto}
        self.correcao = {}  # (jogador_id, categoria) -> (estado, forma)
        self.votos = {}  # (jogador_id, categoria) -> {eleitor_id: bool}
        self.revisao_encerrada = asyncio.Event()
        self.mensagem = None

    def preencheu_tudo(self, jogador_id):
        itens = self.respostas.get(jogador_id, {})
        return all((itens.get(c) or "").strip() for c in self.categorias)

    def embed_abertura(self):
        embed = discord.Embed(title=f"STOP · Letra {self.letra}", color=COR)
        embed.description = "\n".join(f"• {CATEGORIAS[c]}" for c in self.categorias)
        rodape = f"Termina <t:{self.fim}:R>" if self.aberta else "Rodada encerrada"
        embed.add_field(name="Tempo", value=rodape, inline=True)
        embed.add_field(name="Jogadores", value=str(len(self.respostas)), inline=True)
        return embed


class _ModalRespostas(discord.ui.Modal):
    def __init__(self, rodada, jogador_id):
        super().__init__(title=f"Letra {rodada.letra}")
        self.rodada = rodada
        anteriores = rodada.respostas.get(jogador_id, {})
        self.campos = {}
        for categoria in rodada.categorias:
            campo = discord.ui.TextInput(label=CATEGORIAS[categoria], required=False, max_length=40,
                                         default=anteriores.get(categoria) or None)
            self.campos[categoria] = campo
            self.add_item(campo)

    async def on_submit(self, interaction):
        if not self.rodada.aberta:
            await interaction.response.send_message("A rodada já acabou.", ephemeral=True)
            return
        jogador = interaction.user
        novo = jogador.id not in self.rodada.respostas
        self.rodada.nomes[jogador.id] = jogador.display_name
        self.rodada.respostas[jogador.id] = {c: campo.value.strip() for c, campo in self.campos.items()}
        await interaction.response.send_message("Respostas salvas.", ephemeral=True)
        if novo and self.rodada.mensagem:
            try:
                await self.rodada.mensagem.edit(embed=self.rodada.embed_abertura())
            except discord.HTTPException:
                pass


class ViewAbertura(discord.ui.View):
    def __init__(self, rodada):
        super().__init__(timeout=rodada.segundos + 60)
        self.rodada = rodada

    @discord.ui.button(label="Responder", style=discord.ButtonStyle.primary)
    async def responder(self, interaction, _botao):
        if not self.rodada.aberta:
            await interaction.response.send_message("A rodada já acabou.", ephemeral=True)
            return
        await interaction.response.send_modal(_ModalRespostas(self.rodada, interaction.user.id))

    @discord.ui.button(label="Stop", style=discord.ButtonStyle.danger)
    async def parar(self, interaction, _botao):  # "stop" já é método da View
        if not self.rodada.preencheu_tudo(interaction.user.id):
            await interaction.response.send_message("Preencha todas as categorias antes do Stop.", ephemeral=True)
            return
        await interaction.response.send_message(f"🛑 **STOP!** por {interaction.user.display_name}")
        self.rodada.encerrar.set()


def _rotulo(rodada, chave):
    jogador_id, categoria = chave
    _estado, forma = rodada.correcao[chave]
    return f"{CATEGORIAS[categoria].split(' (')[0]}: {forma} ({rodada.nomes[jogador_id]})"[:100]


class _MenuVoto(discord.ui.Select):
    """Recusar (respostas que valem) ou Aceitar (dúvidas). A escolha de cada
    eleitor substitui a anterior dele neste menu."""

    def __init__(self, rodada, chaves, aceitar):
        self.rodada = rodada
        self.chaves = chaves[:25]  # teto do Discord
        self.aceitar = aceitar
        opcoes = [discord.SelectOption(label=_rotulo(rodada, c), value=f"{c[0]}|{c[1]}") for c in self.chaves]
        super().__init__(placeholder="Aceitar dúvidas" if aceitar else "Recusar respostas",
                         min_values=0, max_values=len(opcoes), options=opcoes)

    async def callback(self, interaction):
        eleitor = interaction.user.id
        if eleitor not in self.rodada.respostas:
            await interaction.response.send_message("Só quem jogou a rodada vota.", ephemeral=True)
            return
        escolhidas = set(self.values)
        for chave in self.chaves:
            votos = self.rodada.votos.setdefault(chave, {})
            marcada = f"{chave[0]}|{chave[1]}" in escolhidas
            if marcada:
                votos[eleitor] = self.aceitar
            elif votos.get(eleitor) is self.aceitar:
                votos.pop(eleitor)
        await interaction.response.send_message("Voto registrado.", ephemeral=True)


class ViewRevisao(discord.ui.View):
    def __init__(self, rodada, para_recusar, duvidas):
        super().__init__(timeout=SEGUNDOS_REVISAO + 60)
        self.rodada = rodada
        if duvidas:
            self.add_item(_MenuVoto(rodada, duvidas, aceitar=True))
        if para_recusar:
            self.add_item(_MenuVoto(rodada, para_recusar, aceitar=False))

    @discord.ui.button(label="Fechar placar", style=discord.ButtonStyle.secondary, row=2)
    async def fechar(self, interaction, _botao):
        if interaction.user.id != self.rodada.iniciador_id:
            await interaction.response.send_message("Só quem começou a rodada fecha o placar.", ephemeral=True)
            return
        await interaction.response.defer()
        self.rodada.revisao_encerrada.set()


def _marca(estado, vale, final):
    if estado == VAZIA:
        return "—"
    if vale:
        return "✅"
    return "❓" if estado == DUVIDA and not final else "❌"


def _embed_correcao(rodada, final, pontos=None, exemplos=None):
    titulo = f"STOP · Letra {rodada.letra} · " + ("Placar" if final else "Revisão")
    embed = discord.Embed(title=titulo, color=COR)
    jogadores = list(rodada.respostas)
    for categoria in rodada.categorias:
        linhas = []
        for jogador in jogadores:
            estado, forma = rodada.correcao[(jogador, categoria)]
            vale = decidir(estado, rodada.votos.get((jogador, categoria), {}), jogador, jogadores) if final else estado == OK
            pts = (pontos or {}).get(jogador, {}).get(categoria, 0)
            sufixo = f" · {pts}" if final else ""
            linhas.append(f"{_marca(estado, vale, final)} {rodada.nomes[jogador]}: {forma or '—'}{sufixo}")
        if final and exemplos and exemplos.get(categoria):
            linhas.append(f"*Exemplos: {', '.join(exemplos[categoria])}*")
        embed.add_field(name=CATEGORIAS[categoria], value="\n".join(linhas)[:1024], inline=False)
    if final:
        totais = sorted(((sum((pontos or {}).get(j, {}).values()), j) for j in jogadores), reverse=True)
        embed.add_field(name="Total", value="\n".join(f"**{t}** {rodada.nomes[j]}" for t, j in totais), inline=False)
    else:
        embed.set_footer(text=f"Revisão por {SEGUNDOS_REVISAO} s: recuse respostas ou aceite as dúvidas (❓).")
    return embed


async def _corrigir_rodada(rodada):
    com_calliope = await asyncio.to_thread(calliope.disponivel)
    validar = calliope.validar if com_calliope else None
    for jogador, itens in rodada.respostas.items():
        for categoria in rodada.categorias:
            rodada.correcao[(jogador, categoria)] = await asyncio.to_thread(
                corrigir, itens.get(categoria), rodada.letra, categoria, validar)
    return com_calliope


async def _finalizar(rodada, com_calliope):
    jogadores = list(rodada.respostas)
    validas = {c: {} for c in rodada.categorias}
    aprovadas = []
    for (jogador, categoria), (estado, forma) in rodada.correcao.items():
        if decidir(estado, rodada.votos.get((jogador, categoria), {}), jogador, jogadores):
            validas[categoria][jogador] = forma
            if estado == DUVIDA:
                aprovadas.append((forma, categoria))
    pontos = pontuar(validas)
    exemplos = {}
    if com_calliope:
        for forma, categoria in aprovadas:
            await asyncio.to_thread(calliope.aceitar, forma, categoria)
        for categoria in rodada.categorias:
            lista = await asyncio.to_thread(calliope.exemplos, rodada.letra, categoria, 3)
            if lista:
                exemplos[categoria] = lista
    totais = {j: (rodada.nomes[j], sum(pontos.get(j, {}).values())) for j in jogadores}
    await asyncio.to_thread(db.somar_pontos_stop, rodada.guild_id, semana_atual(), totais)
    return pontos, exemplos


async def conduzir(rodada):
    """Roda a partida inteira depois que a mensagem de abertura saiu."""
    try:
        try:
            await asyncio.wait_for(rodada.encerrar.wait(), timeout=rodada.segundos)
        except asyncio.TimeoutError:
            pass
        rodada.aberta = False
        try:
            await rodada.mensagem.edit(embed=rodada.embed_abertura(), view=None)
        except discord.HTTPException:
            pass
        if not rodada.respostas:
            await rodada.canal.send(f"Ninguém respondeu a letra {rodada.letra}.")
            return
        com_calliope = await _corrigir_rodada(rodada)
        para_recusar = [k for k, (estado, _f) in rodada.correcao.items() if estado == OK]
        duvidas = [k for k, (estado, _f) in rodada.correcao.items() if estado == DUVIDA]
        if len(rodada.respostas) > 1 and (para_recusar or duvidas):
            view = ViewRevisao(rodada, para_recusar, duvidas)
            revisao = await rodada.canal.send(embed=_embed_correcao(rodada, final=False), view=view)
            try:
                await asyncio.wait_for(rodada.revisao_encerrada.wait(), timeout=SEGUNDOS_REVISAO)
            except asyncio.TimeoutError:
                pass
            view.stop()
        else:
            revisao = None
        pontos, exemplos = await _finalizar(rodada, com_calliope)
        embed = _embed_correcao(rodada, final=True, pontos=pontos, exemplos=exemplos)
        if revisao:
            await revisao.edit(embed=embed, view=None)
        else:
            await rodada.canal.send(embed=embed)
    finally:
        _rodadas.pop(rodada.canal.id, None)


async def iniciar(interaction, segundos):
    if interaction.guild is None:
        await interaction.response.send_message("O Stop é jogado num canal de servidor.", ephemeral=True)
        return
    canal = interaction.channel
    if canal.id in _rodadas:
        await interaction.response.send_message("Já tem uma rodada neste canal.", ephemeral=True)
        return
    rodada = Rodada(interaction.guild.id, canal, interaction.user.id, segundos)
    _rodadas[canal.id] = rodada
    try:
        await interaction.response.send_message(embed=rodada.embed_abertura(), view=ViewAbertura(rodada))
        rodada.mensagem = await interaction.original_response()
    except Exception:
        _rodadas.pop(canal.id, None)
        raise
    asyncio.create_task(conduzir(rodada))


def embed_ranking(guild_id, nome_servidor):
    semana = semana_atual()
    linhas = db.ranking_stop(guild_id, semana)
    embed = discord.Embed(title="STOP · Ranking da semana", color=COR)
    if not linhas:
        embed.description = "Ninguém jogou nesta semana."
    else:
        medalhas = ["🥇", "🥈", "🥉"]
        embed.description = "\n".join(
            f"{medalhas[i] if i < 3 else f'{i + 1}.'} **{l['nome']}** · {l['pontos']} pts em {l['rodadas']} rodada(s)"
            for i, l in enumerate(linhas))
    embed.set_footer(text=f"{nome_servidor} · {semana}")
    return embed

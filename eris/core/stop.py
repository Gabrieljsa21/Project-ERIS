# -*- coding: utf-8 -*-
"""Stop (adedanha) em grupo no Discord (2026-12-04).

Fluxo de uma rodada (`/stop jogar`):
1. O ERIS sorteia a letra (baralho próprio por servidor; K, W, X, Y, Q e Z só
   com "Letras difíceis" ligado) e cinco categorias entre as ativas do
   servidor. Cinco porque o formulário do Discord aceita no máximo cinco
   campos. A letra também sai numa imagem, porque na fonte do Discord o I
   maiúsculo é igual ao l minúsculo.
2. Cada jogador aperta "Responder" e preenche o formulário em privado. Quem
   preencheu tudo pode apertar "Stop" e encerrar antes do tempo.
3. Correção: a resposta precisa começar com a letra. Com a CALLIOPE no ar, a
   base dela corrige; palavra que ela não conhece fica em dúvida. Sem a
   CALLIOPE, toda resposta com a letra certa vale até ser contestada.
4. Revisão: os jogadores recusam respostas e aprovam as dúvidas por dois
   menus. Vale a maioria dos outros jogadores (o autor não vota na própria).
   O autor de uma dúvida pode corrigir a grafia dela ("Corrigir grafia"),
   para a base da CALLIOPE não aprender erro de digitação.
5. Placar: 10 pontos por resposta única, 5 por repetida (mesma palavra, sem
   olhar acento nem maiúscula), 0 por inválida. Os pontos somam no ranking
   semanal do servidor (`db.somar_pontos_stop`).

`/stop config` ajusta tempo, revisão, letras difíceis e categorias por
servidor (`db.salvar_config_stop`); só quem gerencia o servidor altera.

A rodada vive só na memória: um reinício no meio perde a rodada em curso."""
import asyncio
import datetime
import functools
import io
import os
import random
import time
import unicodedata

import discord

from eris import db
from eris.core import seguranca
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
    # CALLIOPE 0.13.0 (pedido do usuário: "Podia ter mais categorias
    # sugeridas, como cantor/ator, adjetivo"). Ficam fora do padrão: quem
    # gerencia o servidor liga no /stop config.
    "cantor": "Cantor ou banda",
    "ator": "Ator ou atriz",
    "adjetivo": "Adjetivo",
    "verbo": "Verbo",
    "esporte": "Esporte",
    "carro": "Carro",
    "novela": "Novela",
    "game": "Game",
    "personagem": "Personagem",
}
CATEGORIAS_PADRAO = ["nome", "cep", "animal", "fruta", "cor", "marca", "objeto", "profissao", "comida",
                     "filme_serie", "parte_do_corpo", "time"]
LETRAS = "ABCDEFGHIJLMNOPRSTUV"
LETRAS_DIFICEIS = "KQWXYZ"
CATEGORIAS_POR_RODADA = 5
PONTOS_UNICA = 10
PONTOS_REPETIDA = 5
COR = 0xD4AF37  # dourado da maçã da ERIS

OPCOES_TEMPO = (60, 90, 120, 180, 300)
OPCOES_REVISAO = (30, 60, 90)
CONFIG_PADRAO = {"tempo": 120, "revisao": 60, "dificeis": False, "categorias": CATEGORIAS_PADRAO}

# Estados de uma resposta depois da correção.
VAZIA, LETRA_ERRADA, OK, DUVIDA = "vazia", "letra", "ok", "duvida"

_baralhos = {}  # (guild_id, dificeis) -> letras que ainda não saíram
_rodadas = {}  # canal_id -> Rodada em andamento (resposta ou revisão)


# --------------------------------------------------------------------------
# Regras (sem Discord, testáveis)
# --------------------------------------------------------------------------

def normalizar(texto):
    """Minúsculas, sem acento e com espaços simples: "  São  Paulo" -> "sao paulo"."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn")
    return " ".join(sem_acento.lower().split())


def mostrar_letra(letra):
    """"I · i": as duas formas, para o I não passar por l na fonte do Discord."""
    return f"{letra.upper()} · {letra.lower()}"


def config(guild_id):
    """Configuração do servidor com os padrões preenchidos e valores fora da
    lista descartados (o banco pode ter algo de uma versão antiga)."""
    return _normalizar_config(db.obter_config_stop(guild_id))


def salvar_config(guild_id, cfg):
    """Grava só o que é válido e devolve a configuração que vale agora. Usada
    pelo `/stop config` e pela aba Stop da GAIA (`POST /stop_config`)."""
    cfg = _normalizar_config(cfg)
    db.salvar_config_stop(guild_id, cfg)
    return cfg


def opcoes_config():
    """O que a aba Stop da GAIA precisa para montar os controles sem repetir
    as listas daqui."""
    return {"tempo": list(OPCOES_TEMPO), "revisao": list(OPCOES_REVISAO),
            "categorias": {c: nome.split(" (")[0] for c, nome in CATEGORIAS.items()},
            "minimo_categorias": CATEGORIAS_POR_RODADA}


def _normalizar_config(salva):
    cfg = dict(CONFIG_PADRAO)
    if salva.get("tempo") in OPCOES_TEMPO:
        cfg["tempo"] = salva["tempo"]
    if salva.get("revisao") in OPCOES_REVISAO:
        cfg["revisao"] = salva["revisao"]
    cfg["dificeis"] = bool(salva.get("dificeis", False))
    categorias = [c for c in salva.get("categorias") or [] if c in CATEGORIAS]
    if len(categorias) >= CATEGORIAS_POR_RODADA:
        cfg["categorias"] = categorias
    return cfg


def sortear_letra(guild_id, dificeis=False, rng=random):
    """Tira uma letra do baralho do servidor; só repete depois de passar por todas."""
    chave = (guild_id, bool(dificeis))
    baralho = _baralhos.get(chave)
    if not baralho:
        baralho = list(LETRAS + (LETRAS_DIFICEIS if dificeis else ""))
        rng.shuffle(baralho)
        _baralhos[chave] = baralho
    return baralho.pop()


def sortear_categorias(ativas=None, rng=random):
    return rng.sample(list(ativas or CATEGORIAS_PADRAO), CATEGORIAS_POR_RODADA)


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
# Imagem da letra
# --------------------------------------------------------------------------

# Verdana Bold: vem com o Windows e desenha o I maiúsculo com serifas, então
# ele não se confunde com o l minúsculo.
_FONTE_LETRA = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "verdanab.ttf")
ARQUIVO_LETRA = "letra.png"


@functools.lru_cache(maxsize=32)
def imagem_letra(letra):
    """PNG da letra em dourado sobre um quadrado escuro arredondado."""
    from PIL import Image, ImageDraw, ImageFont

    lado = 160
    imagem = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    desenho.rounded_rectangle((0, 0, lado - 1, lado - 1), radius=28, fill=(30, 31, 34, 255))
    try:
        fonte = ImageFont.truetype(_FONTE_LETRA, 112)
    except OSError:
        fonte = ImageFont.load_default(112)
    cor = ((COR >> 16) & 255, (COR >> 8) & 255, COR & 255, 255)
    desenho.text((lado / 2, lado / 2), letra.upper(), font=fonte, fill=cor, anchor="mm")
    saida = io.BytesIO()
    imagem.save(saida, "PNG")
    return saida.getvalue()


def _arquivo_letra(letra):
    return discord.File(io.BytesIO(imagem_letra(letra)), filename=ARQUIVO_LETRA)


# --------------------------------------------------------------------------
# Rodada no Discord
# --------------------------------------------------------------------------

class Rodada:
    def __init__(self, guild_id, canal, iniciador_id, segundos=None, cfg=None):
        cfg = cfg or CONFIG_PADRAO
        self.guild_id = guild_id
        self.canal = canal
        self.iniciador_id = iniciador_id
        self.letra = sortear_letra(guild_id, cfg["dificeis"])
        self.categorias = sortear_categorias(cfg["categorias"])
        self.segundos = segundos or cfg["tempo"]
        self.segundos_revisao = cfg["revisao"]
        self.fim = int(time.time()) + self.segundos
        self.aberta = True
        self.encerrar = asyncio.Event()
        self.nomes = {}  # jogador_id -> nome de exibição
        self.respostas = {}  # jogador_id -> {categoria: texto}
        self.correcao = {}  # (jogador_id, categoria) -> (estado, forma)
        self.votos = {}  # (jogador_id, categoria) -> {eleitor_id: bool}
        self.com_calliope = False
        self.revisao_encerrada = asyncio.Event()
        self.mensagem = None
        self.mensagem_revisao = None

    def preencheu_tudo(self, jogador_id):
        itens = self.respostas.get(jogador_id, {})
        return all((itens.get(c) or "").strip() for c in self.categorias)

    def chaves(self, estado, jogador_id=None):
        return [k for k, (e, _f) in self.correcao.items() if e == estado and jogador_id in (None, k[0])]

    def embed_abertura(self):
        embed = discord.Embed(title=f"STOP · Letra {mostrar_letra(self.letra)}", color=COR)
        embed.set_thumbnail(url=f"attachment://{ARQUIVO_LETRA}")
        embed.description = "\n".join(f"• {CATEGORIAS[c]}" for c in self.categorias)
        rodape = f"Termina <t:{self.fim}:R>" if self.aberta else "Rodada encerrada"
        embed.add_field(name="Tempo", value=rodape, inline=True)
        embed.add_field(name="Jogadores", value=str(len(self.respostas)), inline=True)
        return embed


class _ModalRespostas(discord.ui.Modal):
    def __init__(self, rodada, jogador_id):
        super().__init__(title=f"Letra {mostrar_letra(rodada.letra)}")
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


class _ModalGrafia(discord.ui.Modal):
    """Um campo por dúvida do autor, já preenchido com o que ele digitou."""

    def __init__(self, rodada, chaves):
        super().__init__(title="Corrigir grafia")
        self.rodada = rodada
        self.campos = {}
        for chave in chaves[:5]:
            campo = discord.ui.TextInput(label=CATEGORIAS[chave[1]], max_length=40,
                                         default=rodada.correcao[chave][1])
            self.campos[chave] = campo
            self.add_item(campo)

    async def on_submit(self, interaction):
        if self.rodada.revisao_encerrada.is_set():
            await interaction.response.send_message("A revisão já acabou.", ephemeral=True)
            return
        validar = calliope.validar if self.rodada.com_calliope else None
        recusadas = []
        for (jogador, categoria), campo in self.campos.items():
            novo = " ".join(campo.value.split())
            if novo == self.rodada.correcao[(jogador, categoria)][1]:
                continue
            estado, forma = await asyncio.to_thread(corrigir, novo, self.rodada.letra, categoria, validar)
            if estado in (OK, DUVIDA):
                self.rodada.correcao[(jogador, categoria)] = (estado, forma)
            else:
                recusadas.append(novo or "(vazio)")
        aviso = "Grafia corrigida." if not recusadas else f"Ignorado, não começa com {self.rodada.letra}: {', '.join(recusadas)}."
        await interaction.response.send_message(aviso, ephemeral=True)
        await _atualizar_revisao(self.rodada)


class ViewRevisao(discord.ui.View):
    def __init__(self, rodada):
        super().__init__(timeout=rodada.segundos_revisao + 60)
        self.rodada = rodada
        if len(rodada.respostas) > 1:
            duvidas, para_recusar = rodada.chaves(DUVIDA), rodada.chaves(OK)
            if duvidas:
                self.add_item(_MenuVoto(rodada, duvidas, aceitar=True))
            if para_recusar:
                self.add_item(_MenuVoto(rodada, para_recusar, aceitar=False))

    @discord.ui.button(label="Corrigir grafia", style=discord.ButtonStyle.secondary, row=2)
    async def grafia(self, interaction, _botao):
        minhas = self.rodada.chaves(DUVIDA, interaction.user.id)
        if not minhas:
            await interaction.response.send_message("Você não tem dúvidas (❓) nesta rodada.", ephemeral=True)
            return
        await interaction.response.send_modal(_ModalGrafia(self.rodada, minhas))

    @discord.ui.button(label="Fechar placar", style=discord.ButtonStyle.secondary, row=2)
    async def fechar(self, interaction, _botao):
        if interaction.user.id != self.rodada.iniciador_id:
            await interaction.response.send_message("Só quem começou a rodada fecha o placar.", ephemeral=True)
            return
        await interaction.response.defer()
        self.rodada.revisao_encerrada.set()


async def _atualizar_revisao(rodada):
    """Redesenha a revisão depois de uma correção de grafia (as opções dos
    menus mudam; os votos ficam guardados na rodada)."""
    if rodada.mensagem_revisao is None or rodada.revisao_encerrada.is_set():
        return
    try:
        await rodada.mensagem_revisao.edit(embed=_embed_correcao(rodada, final=False), view=ViewRevisao(rodada))
    except discord.HTTPException:
        pass


def _marca(estado, vale, final):
    if estado == VAZIA:
        return "—"
    if vale:
        return "✅"
    return "❓" if estado == DUVIDA and not final else "❌"


def _embed_correcao(rodada, final, pontos=None, exemplos=None):
    titulo = f"STOP · Letra {mostrar_letra(rodada.letra)} · " + ("Placar" if final else "Revisão")
    embed = discord.Embed(title=titulo, color=COR)
    embed.set_thumbnail(url=f"attachment://{ARQUIVO_LETRA}")
    jogadores = list(rodada.respostas)
    for categoria in rodada.categorias:
        linhas = []
        for jogador in jogadores:
            estado, forma = rodada.correcao[(jogador, categoria)]
            vale = decidir(estado, rodada.votos.get((jogador, categoria), {}), jogador, jogadores) if final else estado == OK
            pts = (pontos or {}).get(jogador, {}).get(categoria, 0)
            sufixo = f" · {pts}" if final else ""
            if estado == LETRA_ERRADA:
                sufixo += f" *(não começa com {rodada.letra.upper()})*"
            linhas.append(f"{_marca(estado, vale, final)} {rodada.nomes[jogador]}: {forma or '—'}{sufixo}")
        if final and exemplos and exemplos.get(categoria):
            linhas.append(f"*Exemplos: {', '.join(exemplos[categoria])}*")
        embed.add_field(name=CATEGORIAS[categoria], value="\n".join(linhas)[:1024], inline=False)
    if final:
        totais = sorted(((sum((pontos or {}).get(j, {}).values()), j) for j in jogadores), reverse=True)
        embed.add_field(name="Total", value="\n".join(f"**{t}** {rodada.nomes[j]}" for t, j in totais), inline=False)
    else:
        fim = int(time.time()) + rodada.segundos_revisao
        embed.add_field(name="Revisão", value=f"Fecha <t:{fim}:R>. Recuse respostas, aceite as dúvidas (❓) ou corrija a grafia das suas.", inline=False)
    return embed


async def _corrigir_rodada(rodada):
    rodada.com_calliope = await asyncio.to_thread(calliope.disponivel)
    validar = calliope.validar if rodada.com_calliope else None
    for jogador, itens in rodada.respostas.items():
        for categoria in rodada.categorias:
            rodada.correcao[(jogador, categoria)] = await asyncio.to_thread(
                corrigir, itens.get(categoria), rodada.letra, categoria, validar)


async def _finalizar(rodada):
    jogadores = list(rodada.respostas)
    validas = {c: {} for c in rodada.categorias}
    aprovadas = []
    for (jogador, categoria), (estado, forma) in rodada.correcao.items():
        if decidir(estado, rodada.votos.get((jogador, categoria), {}), jogador, jogadores):
            validas[categoria][jogador] = forma
            # Sozinho, a dúvida vale ponto, mas só entra na base da CALLIOPE
            # quando outro jogador aprovou: senão qualquer coisa viraria palavra.
            if estado == DUVIDA and len(jogadores) > 1:
                aprovadas.append((forma, categoria))
    pontos = pontuar(validas)
    exemplos = {}
    if rodada.com_calliope:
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
            await rodada.canal.send(f"Ninguém respondeu a letra {mostrar_letra(rodada.letra)}.")
            return
        await _corrigir_rodada(rodada)
        # Revisão: com mais de um jogador para votar, ou com dúvida para o
        # autor poder corrigir a grafia antes de ela ir para a base.
        if (len(rodada.respostas) > 1 and rodada.chaves(OK)) or rodada.chaves(DUVIDA):
            rodada.mensagem_revisao = await rodada.canal.send(
                embed=_embed_correcao(rodada, final=False), view=ViewRevisao(rodada),
                file=_arquivo_letra(rodada.letra))
            try:
                await asyncio.wait_for(rodada.revisao_encerrada.wait(), timeout=rodada.segundos_revisao)
            except asyncio.TimeoutError:
                pass
            rodada.revisao_encerrada.set()
        pontos, exemplos = await _finalizar(rodada)
        embed = _embed_correcao(rodada, final=True, pontos=pontos, exemplos=exemplos)
        if rodada.mensagem_revisao:
            await rodada.mensagem_revisao.edit(embed=embed, view=None)
        else:
            await rodada.canal.send(embed=embed, file=_arquivo_letra(rodada.letra))
    finally:
        _rodadas.pop(rodada.canal.id, None)


async def iniciar(interaction, segundos=None):
    if interaction.guild is None:
        await interaction.response.send_message("O Stop é jogado num canal de servidor.", ephemeral=True)
        return
    canal = interaction.channel
    if canal.id in _rodadas:
        await interaction.response.send_message("Já tem uma rodada neste canal.", ephemeral=True)
        return
    cfg = await asyncio.to_thread(config, interaction.guild.id)
    rodada = Rodada(interaction.guild.id, canal, interaction.user.id, segundos, cfg)
    _rodadas[canal.id] = rodada
    try:
        await interaction.response.send_message(embed=rodada.embed_abertura(), view=ViewAbertura(rodada),
                                                file=_arquivo_letra(rodada.letra))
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


# --------------------------------------------------------------------------
# /stop config
# --------------------------------------------------------------------------

def pode_configurar(membro):
    permissoes = getattr(membro, "guild_permissions", None)
    return bool(permissoes and permissoes.manage_guild) or seguranca.eh_dono(membro.id)


def embed_config(cfg, nome_servidor, pode_editar):
    embed = discord.Embed(title="STOP · CONFIGURAÇÕES", color=COR)
    embed.add_field(name="Tempo", value=f"{cfg['tempo']} s", inline=True)
    embed.add_field(name="Revisão", value=f"{cfg['revisao']} s", inline=True)
    embed.add_field(name="Letras difíceis", value="Ligadas" if cfg["dificeis"] else "Desligadas", inline=True)
    embed.add_field(name=f"Categorias ({len(cfg['categorias'])})",
                    value=", ".join(CATEGORIAS[c].split(" (")[0] for c in cfg["categorias"]), inline=False)
    rodape = nome_servidor if pode_editar else f"{nome_servidor} · só quem gerencia o servidor altera"
    embed.set_footer(text=rodape)
    return embed


class ViewConfig(discord.ui.View):
    def __init__(self, guild_id, cfg):
        super().__init__(timeout=600)
        self.guild_id = guild_id
        self.cfg = cfg
        self.add_item(_MenuConfig(self, "tempo", "Tempo", OPCOES_TEMPO))
        self.add_item(_MenuConfig(self, "revisao", "Revisão", OPCOES_REVISAO))
        self.add_item(_MenuCategorias(self))
        self.dificeis.style = discord.ButtonStyle.success if cfg["dificeis"] else discord.ButtonStyle.secondary

    async def salvar(self, interaction):
        if not pode_configurar(interaction.user):
            await interaction.response.send_message("Só quem gerencia o servidor altera.", ephemeral=True)
            return
        self.cfg = await asyncio.to_thread(salvar_config, self.guild_id, self.cfg)
        await interaction.response.edit_message(embed=embed_config(self.cfg, interaction.guild.name, True),
                                                view=ViewConfig(self.guild_id, self.cfg))

    @discord.ui.button(label="Letras difíceis", row=3)
    async def dificeis(self, interaction, _botao):
        self.cfg = {**self.cfg, "dificeis": not self.cfg["dificeis"]}
        await self.salvar(interaction)


class _MenuConfig(discord.ui.Select):
    def __init__(self, view, chave, rotulo, valores):
        self.painel = view
        self.chave = chave
        atual = view.cfg[chave]
        opcoes = [discord.SelectOption(label=f"{v} s", value=str(v), default=v == atual) for v in valores]
        super().__init__(placeholder=rotulo, options=opcoes, row=0 if chave == "tempo" else 1)

    async def callback(self, interaction):
        self.painel.cfg = {**self.painel.cfg, self.chave: int(self.values[0])}
        await self.painel.salvar(interaction)


class _MenuCategorias(discord.ui.Select):
    def __init__(self, view):
        self.painel = view
        ativas = set(view.cfg["categorias"])
        opcoes = [discord.SelectOption(label=nome.split(" (")[0], value=c, default=c in ativas)
                  for c, nome in CATEGORIAS.items()]
        super().__init__(placeholder="Categorias", options=opcoes, row=2,
                         min_values=CATEGORIAS_POR_RODADA, max_values=len(opcoes))

    async def callback(self, interaction):
        escolhidas = [c for c in CATEGORIAS if c in self.values]  # mantém a ordem da lista
        self.painel.cfg = {**self.painel.cfg, "categorias": escolhidas}
        await self.painel.salvar(interaction)


async def abrir_config(interaction):
    cfg = await asyncio.to_thread(config, interaction.guild.id)
    editar = pode_configurar(interaction.user)
    embed = embed_config(cfg, interaction.guild.name, editar)
    if editar:
        await interaction.response.send_message(embed=embed, view=ViewConfig(interaction.guild.id, cfg), ephemeral=True)
    else:
        await interaction.response.send_message(embed=embed, ephemeral=True)

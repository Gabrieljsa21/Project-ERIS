# componente: guarda-local v1 (fonte: Project-GAIA/componentes/guarda_local.py; atualizar com scripts/componentes.py)
"""Trava dos servidores locais contra páginas abertas no navegador, só com a biblioteca padrão.

Escutar só em 127.0.0.1 barra outros aparelhos, mas não uma página da internet aberta no navegador deste PC: ela
manda pedidos para `http://127.0.0.1:<porta>` (CSRF) e, apontando o próprio domínio para 127.0.0.1 (DNS rebinding),
também lê as respostas. A trava recusa com 403:

- `Host` que não é este PC: o navegador manda sempre o domínio da página, mesmo apontado para cá;
- `Origin` ou `Sec-Fetch-Site` de fora: o navegador preenche e a página não consegue mudar. `same-site` também é
  de fora, porque outra porta do mesmo PC é outro programa.

Quem não é navegador (GAIA, satélites, scripts) não manda `Origin` nem `Sec-Fetch-Site` e passa direto. Isto não é
autenticação: programa que já roda neste PC, ou aparelho que alcança a porta, continua entrando.

    class _API(GuardaLocal, BaseHTTPRequestHandler):   # GuardaLocal antes
        ...

    app.add_middleware(GuardaASGI)                      # FastAPI e Starlette; por último, para ser a primeira a rodar

Servidor que também atende em outro endereço (o IP do Tailscale, por exemplo) informa os nomes extras, sem porta:
`hosts_extras = ("100.64.0.1",)` na classe ou `GuardaASGI(app, hosts=...)`. `hosts` pode ser uma função, para endereço
que muda com o programa aberto. Nos testes, `TestClient(app, base_url="http://127.0.0.1")`.

Componente do ecossistema (`Project-GAIA/docs/COMPONENTES.md`): cada projeto leva uma cópia idêntica, sem pacote
compartilhado. Mudança se faz na fonte e se espalha com `scripts/componentes.py`.
"""

import json
import logging

log = logging.getLogger(__name__)

HOSTS_LOCAIS = frozenset({"127.0.0.1", "localhost", "[::1]"})
LIMITE_DESCARTE = 1 << 20   # corpo lido e jogado fora antes do 403, para a resposta chegar a quem mandou


def _nome(endereco: str) -> str:
    """`127.0.0.1:8790` -> `127.0.0.1`; `[::1]:80` -> `[::1]`."""
    endereco = endereco.strip().lower()
    if endereco.startswith("["):
        return endereco.partition("]")[0] + "]"
    return endereco.partition(":")[0]


def motivo_recusa(host: str | None, origem: str | None, sec_fetch_site: str | None, hosts=()) -> str | None:
    """Por que recusar o pedido, ou None se ele pode seguir. Cabeçalho ausente chega como None."""
    aceitos = HOSTS_LOCAIS | {h.lower() for h in (hosts() if callable(hosts) else hosts) if h}
    host = (host or "").strip().lower()
    if _nome(host) not in aceitos:
        return "host"
    if origem is not None:
        esquema, _, resto = origem.strip().lower().partition("://")
        if esquema not in ("http", "https") or resto != host:   # `null` (iframe isolado, arquivo) cai aqui
            return "origem"
    if (sec_fetch_site or "none").strip().lower() not in ("none", "same-origin"):
        return "origem"
    return None


def _corpo_recusa(motivo: str) -> bytes:
    return json.dumps({"erro": "pedido recusado", "motivo": motivo}).encode("utf-8")


class GuardaLocal:
    """Mixin para `BaseHTTPRequestHandler`: o pedido recusado nem chega ao `do_GET`/`do_POST`."""

    hosts_extras = ()

    def parse_request(self) -> bool:
        if not super().parse_request():
            return False
        # Cabeçalho repetido não acontece em navegador; juntar tudo faz o par estranho ser recusado.
        valores = {n: self.headers.get_all(n) for n in ("Host", "Origin", "Sec-Fetch-Site")}
        host, origem, site = (",".join(v) if v else None for v in valores.values())
        motivo = motivo_recusa(host, origem, site, type(self).hosts_extras)
        if motivo is None:
            return True
        log.warning("Pedido de página de navegador recusado (%s): %s %s", motivo, self.command,
                    self.path.partition("?")[0][:80])
        self.close_connection = True
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
            if 0 < tamanho <= LIMITE_DESCARTE:
                self.rfile.read(tamanho)
            corpo = _corpo_recusa(motivo)
            self.send_response(403)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)
        except (OSError, ValueError):
            pass
        return False


class GuardaASGI:
    """Middleware ASGI puro (HTTP e WebSocket), sem importar o framework."""

    def __init__(self, app, hosts=()):
        self.app = app
        self.hosts = hosts

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        cab: dict[bytes, list[str]] = {}
        for nome, valor in scope.get("headers") or []:
            cab.setdefault(nome.lower(), []).append(valor.decode("latin-1"))
        host, origem, site = (",".join(cab[n]) if n in cab else None for n in (b"host", b"origin", b"sec-fetch-site"))
        motivo = motivo_recusa(host, origem, site, self.hosts)
        if motivo is None:
            return await self.app(scope, receive, send)
        log.warning("Pedido de página de navegador recusado (%s): %s %s", motivo, scope.get("method", "WS"),
                    scope.get("path", "")[:80])
        if scope["type"] == "websocket":
            await receive()
            return await send({"type": "websocket.close", "code": 1008})
        corpo = _corpo_recusa(motivo)
        await send({"type": "http.response.start", "status": 403,
                    "headers": [(b"content-type", b"application/json; charset=utf-8"),
                                (b"content-length", str(len(corpo)).encode())]})
        await send({"type": "http.response.body", "body": corpo})

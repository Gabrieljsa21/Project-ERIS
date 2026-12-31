"""A ponte recusa pedido de página aberta no navegador (CSRF e DNS rebinding)."""
import http.client
import threading
from http.server import ThreadingHTTPServer

from eris import api_bridge
from eris.core import musica


def _pedir(porta, metodo, rota, **cabecalhos):
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    try:
        conexao.request(metodo, rota, body=b"{}" if metodo == "POST" else None,
                        headers={k.replace("_", "-"): v for k, v in cabecalhos.items()})
        return conexao.getresponse().status
    finally:
        conexao.close()


def testar_pagina_de_fora_nao_alcanca_a_ponte():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), api_bridge._API)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    porta = servidor.server_port
    aqui = f"http://127.0.0.1:{porta}"
    try:
        for metodo in ("GET", "POST"):
            for fora in ({"Host": f"site.example:{porta}"}, {"Origin": "https://site.example"}, {"Origin": "null"},
                         {"Origin": "http://127.0.0.1:1"}, {"Sec_Fetch_Site": "cross-site"},
                         {"Sec_Fetch_Site": "same-site"}):
                assert _pedir(porta, metodo, "/rota-que-nao-existe", **fora) == 403, (metodo, fora)
            # GAIA e satélites (sem cabeçalho de navegador) e a própria página passam: 404, da rota
            for daqui in ({}, {"Host": f"localhost:{porta}"}, {"Origin": aqui, "Sec_Fetch_Site": "same-origin"}):
                assert _pedir(porta, metodo, "/rota-que-nao-existe", **daqui) == 404, (metodo, daqui)
    finally:
        servidor.shutdown()
        servidor.server_close()


def testar_musica_so_abre_endereco_do_youtube():
    for link in ("https://www.youtube.com/watch?v=abc", "https://youtu.be/abc", "http://music.youtube.com/watch?v=abc"):
        assert musica._alvo_da_busca(link) == link
    for outro in ("http://127.0.0.1:8768/config", "http://localhost/x", "file:///C:/x.mp3", "https://youtube.com.mal.example/a",
                  "https://youtube.com@mal.example/a", "http://[::1", "bilisearch:x", "Queen Bohemian Rhapsody"):
        assert musica._alvo_da_busca(outro) == f"ytsearch1:{outro}"

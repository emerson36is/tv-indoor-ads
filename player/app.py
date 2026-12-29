#!/usr/bin/env python3
# TV Indoor Ads - Player Orange Pi
# Sincroniza playlist, toca offline, busca noticias RSS, heartbeat e exibicoes.
import json, os, hashlib, threading, time, urllib.request, re, html
import xml.etree.ElementTree as ET
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
MEDIA = os.path.join(BASE, "media")
STATIC = os.path.join(BASE, "static")
CONFIG_FILE = os.path.join(BASE, "config.json")
PLAYLIST_FILE = os.path.join(BASE, "playlist.json")
NOTICIAS_FILE = os.path.join(BASE, "noticias.json")
LOG_FILE = os.path.join(BASE, "exibicoes.jsonl")
CONFIG = json.load(open(CONFIG_FILE, encoding="utf-8"))
lock = threading.Lock()

PORTAIS = {
    "g1": "https://g1.globo.com/rss/g1/",
    "g1_alagoas": "https://g1.globo.com/al/alagoas/rss2.xml",
    "uol": "https://rss.uol.com.br/feed/noticias.xml",
    "r7": "https://www.r7.com/data/rss/brasil.xml",
    "gazetaweb": "https://www.gazetaweb.com/feed/",
}

def agora():
    return datetime.now(timezone.utc).isoformat()

def headers():
    return {"Authorization": f"Bearer {CONFIG['token']}", "X-TV-ID": CONFIG["tv_id"], "Content-Type": "application/json"}

def baixar(url, destino, hash_esperado=None):
    tmp = destino + ".tmp"
    urllib.request.urlretrieve(url, tmp)
    if hash_esperado:
        h = hashlib.md5(open(tmp, "rb").read()).hexdigest()
        if h != hash_esperado:
            os.remove(tmp); raise ValueError("hash invalido")
    os.replace(tmp, destino)

def salvar_config():
    tmp = CONFIG_FILE + ".tmp"
    json.dump(CONFIG, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_FILE)

def sincronizar():
    while True:
        try:
            req = urllib.request.Request(CONFIG["api_url"] + "/api/player/playlist", headers=headers())
            with urllib.request.urlopen(req, timeout=20) as r:
                nova = json.load(r)
            atual = json.load(open(PLAYLIST_FILE, encoding="utf-8")) if os.path.exists(PLAYLIST_FILE) else {}
            if nova.get("versao") != atual.get("versao"):
                for item in nova.get("itens", []):
                    if item["tipo"] in ("video", "imagem") and item.get("url"):
                        nome = os.path.basename(item["url"].split("?")[0])
                        item["arquivo"] = nome
                        destino = os.path.join(MEDIA, nome)
                        if not os.path.exists(destino):
                            baixar(item["url"], destino, item.get("hash"))
                cfg = nova.get("config") or {}
                if cfg:
                    antiga = CONFIG.get("noticias", {})
                    for chave in ("empresa_nome", "cidade", "orientacao", "rotacao"):
                        if cfg.get(chave): CONFIG[chave] = cfg[chave]
                    if cfg.get("noticias"): CONFIG["noticias"] = cfg["noticias"]
                    salvar_config()
                    nova_cfg = CONFIG.get("noticias", {})
                    if antiga.get("portal") != nova_cfg.get("portal") or antiga.get("rss_url") != nova_cfg.get("rss_url"):
                        if os.path.exists(NOTICIAS_FILE): os.remove(NOTICIAS_FILE)
                with lock:
                    tmp = PLAYLIST_FILE + ".tmp"
                    json.dump(nova, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
                    os.replace(tmp, PLAYLIST_FILE)
                print(f"[{agora()}] playlist atualizada v{nova.get('versao')}", flush=True)
        except Exception as e:
            print(f"[{agora()}] sync falhou, mantendo local: {e}", flush=True)
        time.sleep(CONFIG.get("sync_seconds", 900))

def heartbeat_e_logs():
    while True:
        try:
            logs = []
            if os.path.exists(LOG_FILE):
                with lock:
                    linhas = open(LOG_FILE, encoding="utf-8").read().strip().splitlines()
                    logs = [json.loads(l) for l in linhas if l.strip()]
                    open(LOG_FILE, "w").close()
            payload = json.dumps({"tv_id": CONFIG["tv_id"], "ts": agora(), "exibicoes": logs}).encode()
            req = urllib.request.Request(CONFIG["api_url"] + "/api/player/heartbeat", data=payload, headers=headers(), method="POST")
            urllib.request.urlopen(req, timeout=20).read()
            print(f"[{agora()}] heartbeat ok, {len(logs)} exibicoes", flush=True)
        except Exception as e:
            print(f"[{agora()}] heartbeat falhou: {e}", flush=True)
        time.sleep(CONFIG.get("heartbeat_seconds", 300))

def limpar(texto):
    return html.unescape(re.sub("<[^>]+>", "", texto or "")).strip()

def buscar_noticias():
    while True:
        try:
            cfg = CONFIG.get("noticias", {})
            portal = cfg.get("portal", "g1")
            url = cfg.get("rss_url") or PORTAIS.get(portal, PORTAIS["g1"])
            req = urllib.request.Request(url, headers={"User-Agent": "TVIndoorAds/1.0"})
            xml = urllib.request.urlopen(req, timeout=20).read()
            raiz = ET.fromstring(xml)
            itens = []
            for item in raiz.findall(".//item")[:10]:
                itens.append({"titulo": limpar(item.findtext("title")),
                              "resumo": limpar(item.findtext("description"))[:220],
                              "link": limpar(item.findtext("link")),
                              "data": limpar(item.findtext("pubDate"))})
            if itens:
                dados = {"portal": portal, "atualizado_em": agora(), "itens": itens}
                tmp = NOTICIAS_FILE + ".tmp"
                json.dump(dados, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
                os.replace(tmp, NOTICIAS_FILE)
                print(f"[{agora()}] noticias {portal}: {len(itens)} itens", flush=True)
        except Exception as e:
            print(f"[{agora()}] noticias falhou, mantendo cache: {e}", flush=True)
        time.sleep(900)

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
    def _json(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path == "/":
            self.path = "/index.html"; self.directory = STATIC; return super().do_GET()
        if self.path == "/api/local/playlist":
            return self._json(open(PLAYLIST_FILE, "rb").read() if os.path.exists(PLAYLIST_FILE) else b'{"versao":0,"itens":[]}')
        if self.path == "/api/local/noticias":
            return self._json(open(NOTICIAS_FILE, "rb").read() if os.path.exists(NOTICIAS_FILE) else b'{"portal":"g1","itens":[]}')
        if self.path == "/api/local/config":
            publico = {"empresa_nome": CONFIG.get("empresa_nome", ""), "cidade": CONFIG.get("cidade", ""),
                       "orientacao": CONFIG.get("orientacao", "horizontal"), "rotacao": CONFIG.get("rotacao", "right"),
                       "noticias": CONFIG.get("noticias", {})}
            return self._json(json.dumps(publico).encode())
        if self.path.startswith("/media/"):
            self.directory = BASE; return super().do_GET()
        self.directory = STATIC; return super().do_GET()
    def do_POST(self):
        if self.path == "/api/local/exibicao":
            tamanho = int(self.headers.get("Content-Length", 0))
            dados = json.loads(self.rfile.read(tamanho) or b"{}")
            dados["tv_id"] = CONFIG["tv_id"]; dados["ts"] = agora()
            with lock:
                with open(LOG_FILE, "a", encoding="utf-8") as f: f.write(json.dumps(dados) + "\n")
            self.send_response(204); self.end_headers(); return
        self.send_response(404); self.end_headers()

if __name__ == "__main__":
    os.makedirs(MEDIA, exist_ok=True)
    threading.Thread(target=sincronizar, daemon=True).start()
    threading.Thread(target=heartbeat_e_logs, daemon=True).start()
    threading.Thread(target=buscar_noticias, daemon=True).start()
    print("Player em http://localhost:8080", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8080), Handler).serve_forever()

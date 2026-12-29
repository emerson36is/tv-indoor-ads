#!/usr/bin/env python3
# TV Indoor Ads - API FastAPI
import os, sqlite3, secrets, hashlib
from datetime import datetime, timezone, date
from fastapi import FastAPI, Header, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "dados.db")
MIDIAS = os.path.join(BASE, "midias")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "troque-esta-chave")
BASE_URL = os.environ.get("BASE_URL", "http://localhost:8000")
os.makedirs(MIDIAS, exist_ok=True)
app = FastAPI(title="TV Indoor Ads API")
app.mount("/midias", StaticFiles(directory=MIDIAS), name="midias")

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS tvs(id TEXT PRIMARY KEY,nome TEXT,local TEXT,token TEXT,empresa_nome TEXT,cidade TEXT,orientacao TEXT DEFAULT 'horizontal',rotacao TEXT DEFAULT 'right',noticias_portal TEXT DEFAULT 'g1_alagoas',noticias_rss TEXT,noticias_intervalo INTEGER DEFAULT 6,noticias_duracao INTEGER DEFAULT 20,noticias_qtd INTEGER DEFAULT 3,noticias_ticker INTEGER DEFAULT 1,ultimo_heartbeat TEXT);
    CREATE TABLE IF NOT EXISTS anunciantes(id INTEGER PRIMARY KEY AUTOINCREMENT,nome TEXT,whatsapp TEXT,plano TEXT);
    CREATE TABLE IF NOT EXISTS campanhas(id INTEGER PRIMARY KEY AUTOINCREMENT,anunciante_id INTEGER,nome TEXT,tipo TEXT,arquivo TEXT,arquivo_vertical TEXT,duracao INTEGER DEFAULT 10,inicio TEXT,fim TEXT,ativa INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS exibicoes(id INTEGER PRIMARY KEY AUTOINCREMENT,tv_id TEXT,campanha_id INTEGER,tipo TEXT,ts TEXT);
    CREATE TABLE IF NOT EXISTS config(chave TEXT PRIMARY KEY,valor TEXT);
    INSERT OR IGNORE INTO config VALUES('versao_playlist','1');
    """); c.commit(); c.close()
init()

def admin(x_admin_key: str = Header(default="")):
    if x_admin_key != ADMIN_KEY: raise HTTPException(401, "chave invalida")

def tv_auth(authorization: str, x_tv_id: str):
    c = db(); row = c.execute("SELECT * FROM tvs WHERE id=?", (x_tv_id,)).fetchone(); c.close()
    if not row or authorization != f"Bearer {row['token']}": raise HTTPException(401, "tv nao autorizada")
    return dict(row)

def bump():
    c = db(); c.execute("UPDATE config SET valor=CAST(valor AS INTEGER)+1 WHERE chave='versao_playlist'"); c.commit(); c.close()

class TVIn(BaseModel):
    id: str; nome: str; local: str = ""; empresa_nome: str = "TV Indoor Ads"; cidade: str = ""
    orientacao: str = "horizontal"; rotacao: str = "right"; noticias_portal: str = "g1_alagoas"
    noticias_rss: str | None = None; noticias_intervalo: int = 6; noticias_duracao: int = 20
    noticias_qtd: int = 3; noticias_ticker: bool = True

class AnuncianteIn(BaseModel):
    nome: str; whatsapp: str = ""; plano: str = "rede"

@app.get("/painel", response_class=HTMLResponse)
def painel():
    return open(os.path.join(BASE, "painel.html"), encoding="utf-8").read()

@app.post("/api/admin/tvs")
def criar_tv(d: TVIn, x_admin_key: str = Header(default="")):
    admin(x_admin_key); token = secrets.token_urlsafe(24); c = db()
    c.execute("INSERT OR REPLACE INTO tvs(id,nome,local,token,empresa_nome,cidade,orientacao,rotacao,noticias_portal,noticias_rss,noticias_intervalo,noticias_duracao,noticias_qtd,noticias_ticker) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (d.id,d.nome,d.local,token,d.empresa_nome,d.cidade,d.orientacao,d.rotacao,d.noticias_portal,d.noticias_rss,d.noticias_intervalo,d.noticias_duracao,d.noticias_qtd,1 if d.noticias_ticker else 0))
    c.commit(); c.close(); bump(); return {"id": d.id, "token": token}

@app.get("/api/admin/tvs")
def listar_tvs(x_admin_key: str = Header(default="")):
    admin(x_admin_key); c = db(); rows = [dict(r) for r in c.execute("SELECT * FROM tvs")]; c.close(); return rows

@app.post("/api/admin/anunciantes")
def criar_anunciante(d: AnuncianteIn, x_admin_key: str = Header(default="")):
    admin(x_admin_key); c = db(); cur = c.execute("INSERT INTO anunciantes(nome,whatsapp,plano) VALUES(?,?,?)",(d.nome,d.whatsapp,d.plano)); c.commit(); i=cur.lastrowid; c.close(); return {"id": i}

@app.get("/api/admin/anunciantes")
def listar_anunciantes(x_admin_key: str = Header(default="")):
    admin(x_admin_key); c=db(); rows=[dict(r) for r in c.execute("SELECT * FROM anunciantes")]; c.close(); return rows

@app.post("/api/admin/campanhas")
async def criar_campanha(anunciante_id: int = Form(...), nome: str = Form(...), tipo: str = Form(...),
    duracao: int = Form(10), inicio: str = Form(...), fim: str = Form(...),
    arquivo: UploadFile = File(...), arquivo_vertical: UploadFile | None = File(None),
    x_admin_key: str = Header(default="")):
    admin(x_admin_key)
    async def salvar(f):
        if not f or not f.filename: return None
        nome_arq = f"{secrets.token_hex(6)}_{os.path.basename(f.filename)}"
        open(os.path.join(MIDIAS, nome_arq), "wb").write(await f.read()); return nome_arq
    arq = await salvar(arquivo); arq_v = await salvar(arquivo_vertical)
    c=db(); cur=c.execute("INSERT INTO campanhas(anunciante_id,nome,tipo,arquivo,arquivo_vertical,duracao,inicio,fim) VALUES(?,?,?,?,?,?,?,?)",
        (anunciante_id,nome,tipo,arq,arq_v,duracao,inicio,fim)); c.commit(); i=cur.lastrowid; c.close(); bump(); return {"id": i}

@app.get("/api/admin/campanhas")
def listar_campanhas(x_admin_key: str = Header(default="")):
    admin(x_admin_key); c=db(); rows=[dict(r) for r in c.execute("SELECT c.*,a.nome anunciante FROM campanhas c LEFT JOIN anunciantes a ON a.id=c.anunciante_id ORDER BY c.id DESC")]; c.close(); return rows

@app.delete("/api/admin/campanhas/{cid}")
def apagar_campanha(cid: int, x_admin_key: str = Header(default="")):
    admin(x_admin_key); c=db(); c.execute("UPDATE campanhas SET ativa=0 WHERE id=?",(cid,)); c.commit(); c.close(); bump(); return {"ok": True}

@app.get("/api/admin/relatorio")
def relatorio(mes: str = "", x_admin_key: str = Header(default="")):
    admin(x_admin_key); mes = mes or date.today().strftime("%Y-%m"); c=db()
    rows=[dict(r) for r in c.execute("""SELECT e.campanha_id,c.nome campanha,a.nome anunciante,e.tv_id,t.nome tv,COUNT(*) exibicoes
        FROM exibicoes e LEFT JOIN campanhas c ON c.id=e.campanha_id LEFT JOIN anunciantes a ON a.id=c.anunciante_id
        LEFT JOIN tvs t ON t.id=e.tv_id WHERE substr(e.ts,1,7)=? GROUP BY e.campanha_id,e.tv_id ORDER BY exibicoes DESC""",(mes,))]
    c.close(); return {"mes": mes, "linhas": rows}

@app.get("/api/player/playlist")
def playlist(authorization: str = Header(default=""), x_tv_id: str = Header(default="")):
    tv = tv_auth(authorization, x_tv_id); hoje = date.today().isoformat(); c=db()
    versao = int(c.execute("SELECT valor FROM config WHERE chave='versao_playlist'").fetchone()[0])
    rows = c.execute("SELECT * FROM campanhas WHERE ativa=1 AND inicio<=? AND fim>=? ORDER BY id",(hoje,hoje)).fetchall(); c.close()
    itens=[]
    for r in rows:
        arquivo = r["arquivo_vertical"] if tv["orientacao"]=="vertical" and r["arquivo_vertical"] else r["arquivo"]
        caminho = os.path.join(MIDIAS, arquivo)
        h = hashlib.md5(open(caminho,"rb").read()).hexdigest() if os.path.exists(caminho) else None
        itens.append({"id":r["id"],"tipo":r["tipo"],"url":f"{BASE_URL}/midias/{arquivo}","duracao":r["duracao"],"hash":h})
    itens.append({"id":0,"tipo":"clima","duracao":10})
    return {"versao":versao,"itens":itens,"config":{"empresa_nome":tv["empresa_nome"],"cidade":tv["cidade"],
        "orientacao":tv["orientacao"],"rotacao":tv["rotacao"],
        "noticias":{"portal":tv["noticias_portal"],"rss_url":tv["noticias_rss"],"intervalo_anuncios":tv["noticias_intervalo"],
        "duracao_segundos":tv["noticias_duracao"],"quantidade_manchetes":tv["noticias_qtd"],"mostrar_ticker":bool(tv["noticias_ticker"])}}}

class Heartbeat(BaseModel):
    tv_id: str; ts: str; exibicoes: list = []

@app.post("/api/player/heartbeat")
def heartbeat(d: Heartbeat, authorization: str = Header(default=""), x_tv_id: str = Header(default="")):
    tv_auth(authorization, x_tv_id); c=db()
    c.execute("UPDATE tvs SET ultimo_heartbeat=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),d.tv_id))
    for e in d.exibicoes:
        c.execute("INSERT INTO exibicoes(tv_id,campanha_id,tipo,ts) VALUES(?,?,?,?)",(d.tv_id,e.get("campanha_id"),e.get("tipo"),e.get("ts")))
    c.commit(); c.close(); return {"ok": True, "recebidas": len(d.exibicoes)}

@app.get("/")
def raiz(): return {"sistema":"TV Indoor Ads API","painel":"/painel"}

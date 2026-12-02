import ipaddress, os, re, socket, sqlite3, unicodedata
from urllib.parse import urljoin, urlparse
import requests
from dotenv import load_dotenv
load_dotenv()
from bs4 import BeautifulSoup
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
app=Flask(__name__); app.secret_key=os.environ.get("SECRET_KEY","dev-only-change-me")
DB=os.environ.get("DATABASE_PATH","instance/nfc.sqlite3"); PASSWORD=os.environ.get("ADMIN_PASSWORD","change-this-password")
os.makedirs(os.path.dirname(DB) or ".",exist_ok=True)
def conn():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
 with conn() as c:
  c.execute("""CREATE TABLE IF NOT EXISTS businesses(id INTEGER PRIMARY KEY,slug TEXT UNIQUE,name TEXT,description TEXT,website TEXT,logo TEXT,cover TEXT,phone TEXT,address TEXT,hours TEXT,instagram TEXT,telegram TEXT,email TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
def safe_url(raw):
 raw=(raw or "").strip()
 if not raw: raise ValueError("Укажи адрес сайта.")
 if "://" not in raw: raw="https://"+raw
 p=urlparse(raw)
 if p.scheme not in ("http","https") or not p.hostname: raise ValueError("Нужен публичный HTTP/HTTPS-сайт.")
 if p.hostname=="localhost" or p.hostname.endswith((".local",".localhost")): raise ValueError("Локальные адреса запрещены.")
 try:
  for item in socket.getaddrinfo(p.hostname,None):
   if not ipaddress.ip_address(item[4][0]).is_global: raise ValueError("Сайт должен иметь публичный IP-адрес.")
 except socket.gaierror: raise ValueError("Не удалось определить адрес сайта.")
 return raw
def extract(raw):
 current=safe_url(raw); headers={"User-Agent":"NFCBusinessCardBot/1.0"}
 for _ in range(4):
  safe_url(current); r=requests.get(current,headers=headers,timeout=12,allow_redirects=False,stream=True)
  if r.is_redirect or r.is_permanent_redirect:
   loc=r.headers.get("Location"); r.close()
   if not loc: break
   current=urljoin(current,loc); continue
  if r.status_code>=400: r.close(); raise ValueError(f"Сайт вернул HTTP {r.status_code}.")
  body=r.raw.read(2_000_000,decode_content=True); r.close(); s=BeautifulSoup(body,"html.parser")
  def meta(*names):
   for n in names:
    t=s.find("meta",attrs={"property":n}) or s.find("meta",attrs={"name":n})
    if t and t.get("content"): return t["content"].strip()
   return ""
  title=s.title.string.strip() if s.title and s.title.string else ""
  links=[urljoin(current,a["href"]) for a in s.find_all("a",href=True)]
  text=s.get_text(" ",strip=True); phone=re.search(r"(?:\+?\d[\d ()-]{7,}\d)",text); email=re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}",text,re.I)
  icon=s.find("link",rel=lambda v: isinstance(v,str) and "icon" in v)
  logo=meta("og:logo") or (urljoin(current,icon["href"]) if icon and icon.get("href") else "")
  return dict(name=(meta("og:site_name") or title)[:160],description=meta("og:description","description")[:600],website=current,logo=urljoin(current,logo) if logo else "",cover=urljoin(current,meta("og:image")) if meta("og:image") else "",phone=phone.group(0) if phone else "",email=email.group(0) if email else "",address="",hours="",instagram=next((x for x in links if "instagram.com/" in x),""),telegram=next((x for x in links if "t.me/" in x),""))
 raise ValueError("Слишком много перенаправлений.")
def slugify(v):
 v=unicodedata.normalize("NFKD",v).encode("ascii","ignore").decode().lower()
 return re.sub(r"[^a-z0-9]+","-",v).strip("-")[:48] or "business"
def gate():
 if not session.get("admin"): return redirect(url_for("login"))
@app.route("/")
def home(): return redirect(url_for("admin"))
@app.route("/admin/login",methods=["GET","POST"])
def login():
 if request.method=="POST":
  if PASSWORD!="change-this-password" and request.form.get("password")==PASSWORD:
   session["admin"]=True; return redirect(url_for("admin"))
  flash("Неверный пароль. Проверь ADMIN_PASSWORD.","error")
 return render_template("login.html")
@app.post("/admin/logout")
def logout(): session.clear(); return redirect(url_for("login"))
@app.route("/admin",methods=["GET","POST"])
def admin():
 g=gate()
 if g:return g
 if request.method=="POST":
  try:
   d=extract(request.form.get("website","")); base=slugify(d["name"]); slug=base; n=2
   with conn() as c:
    while c.execute("SELECT 1 FROM businesses WHERE slug=?",(slug,)).fetchone(): slug=f"{base}-{n}"; n+=1
    keys=list(d); c.execute(f"INSERT INTO businesses(slug,{','.join(keys)}) VALUES(?,{','.join(['?']*len(keys))})",[slug]+[d[k] for k in keys])
   flash("Черновик создан. Проверь и дополни информацию.","success"); return redirect(url_for("edit",slug=slug))
  except Exception as e: flash(str(e),"error")
 with conn() as c: items=c.execute("SELECT * FROM businesses ORDER BY id DESC").fetchall()
 return render_template("dashboard.html",businesses=items)
@app.route("/admin/edit/<slug>",methods=["GET","POST"])
def edit(slug):
 g=gate()
 if g:return g
 keys=["name","description","website","logo","cover","phone","email","address","hours","instagram","telegram"]
 with conn() as c:
  b=c.execute("SELECT * FROM businesses WHERE slug=?",(slug,)).fetchone()
  if not b: abort(404)
  if request.method=="POST":
   vals=[request.form.get(k,"").strip() for k in keys]
   c.execute("UPDATE businesses SET "+",".join(k+"=?" for k in keys)+" WHERE slug=?",vals+[slug])
   flash("Изменения сохранены.","success"); return redirect(url_for("edit",slug=slug))
 return render_template("edit.html",business=b)
@app.route("/p/<slug>")
def public(slug):
 with conn() as c: b=c.execute("SELECT * FROM businesses WHERE slug=?",(slug,)).fetchone()
 if not b: abort(404)
 return render_template("public.html",business=b)
@app.errorhandler(404)
def missing(_): return render_template("404.html"),404
init()
if __name__=="__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",8000)),debug=False)

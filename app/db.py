import sqlite3
from app.config import DB

def connect():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS urls (code TEXT PRIMARY KEY, url TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, clicks INTEGER DEFAULT 0, active INTEGER DEFAULT 1)')
        c.execute('CREATE TABLE IF NOT EXISTS clicks (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, user_agent TEXT, referrer TEXT)')

def create(code, url):
    with connect() as c: c.execute("INSERT INTO urls(code,url) VALUES (?,?)", (code,url))

def lookup(code):
    with connect() as c:
        r=c.execute("SELECT * FROM urls WHERE code=? AND active=1",(code,)).fetchone()
        return dict(r) if r else None

def click(code, agent, referrer):
    with connect() as c:
        c.execute("UPDATE urls SET clicks=clicks+1 WHERE code=?",(code,))
        c.execute("INSERT INTO clicks(code,user_agent,referrer) VALUES (?,?,?)",(code,agent,referrer))

def stats(code):
    with connect() as c:
        r=c.execute("SELECT * FROM urls WHERE code=?",(code,)).fetchone()
        if not r: return None
        e=c.execute("SELECT created_at,user_agent,referrer FROM clicks WHERE code=? ORDER BY id DESC LIMIT 100",(code,)).fetchall()
        return {"url":dict(r),"recent_clicks":[dict(x) for x in e]}

def deactivate(code):
    with connect() as c:
        cur=c.execute("UPDATE urls SET active=0 WHERE code=?",(code,))
        return cur.rowcount > 0

import sqlite3, hashlib, re
from datetime import datetime, timezone
from contextlib import contextmanager
from .config import ROOT, env
def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
class DB:
    def __init__(self, sqlite_path=None):
        self.mysql = sqlite_path is None and bool(env("DB_HOST"))
        if self.mysql:
            import pymysql
            self.conn=pymysql.connect(host=env("DB_HOST"),port=int(env("DB_PORT","3306")),user=env("DB_USER","guardian"),password=env("DB_PASSWORD"),database=env("DB_NAME","guardian"),charset="utf8mb4",cursorclass=pymysql.cursors.DictCursor,autocommit=False,connect_timeout=10,read_timeout=60,write_timeout=60)
        else:
            self.conn=sqlite3.connect(str(sqlite_path or env("SQLITE_PATH",str(ROOT/"guardian.db"))),timeout=30)
            self.conn.row_factory=sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA journal_mode=WAL")
    def execute(self,sql,p=()):
        cur=self.conn.cursor()
        cur.execute(sql.replace("?", "%s") if self.mysql else sql,p)
        return cur
    def rows(self,sql,p=()):
        c=self.execute(sql,p)
        try: return [dict(x) for x in c.fetchall()]
        finally: c.close()
    def one(self,sql,p=()):
        r=self.rows(sql,p); return r[0] if r else None
    def write(self,sql,p=()):
        c=self.execute(sql,p); x=c.lastrowid; c.close(); return x
    def commit(self): self.conn.commit()
    def close(self): self.conn.close()
    def rollback(self): self.conn.rollback()
    def init(self):
        s=(ROOT/"sql"/"mysql.sql").read_text()
        if not self.mysql:
            s=re.sub(r'BIGINT AUTO_INCREMENT PRIMARY KEY','INTEGER PRIMARY KEY AUTOINCREMENT',s)
            s=re.sub(r',?\s*INDEX \w+\([^)]*\)', '',s)
            s=re.sub(r'UNIQUE KEY \w+','UNIQUE',s)
            s=re.sub(r'\) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4',' )',s)
            self.conn.executescript(s)
        else:
            for sql in s.split(";"):
                if sql.strip(): self.write(sql)
        self.commit()
    def upsert(self, table, keys, values):
        # Called by the single serialized worker; identifiers are internal constants.
        names=list(keys)+list(values)
        p=[*keys.values(),*values.values()]
        cols=",".join(names); placeholders=",".join("?" for _ in names)
        if self.mysql:
            clause=",".join(f"{k}=VALUES({k})" for k in values) or f"{names[0]}={names[0]}"
            sql=f"INSERT INTO {table}({cols}) VALUES({placeholders}) ON DUPLICATE KEY UPDATE {clause}"
        else:
            clause=",".join(f"{k}=excluded.{k}" for k in values)
            sql=f"INSERT INTO {table}({cols}) VALUES({placeholders}) ON CONFLICT({','.join(keys)}) "+(f"DO UPDATE SET {clause}" if clause else "DO NOTHING")
        return self.write(sql,p)
    def inventory(self,url,source,family,intended="review",sitemap=False):
        h=digest(url); stamp=now()
        if self.mysql:
            self.write("INSERT INTO urls(url,url_hash,family,source,intended,first_seen,last_seen,in_sitemap) VALUES(?,?,?,?,?,?,?,?) ON DUPLICATE KEY UPDATE last_seen=VALUES(last_seen),in_sitemap=GREATEST(in_sitemap,VALUES(in_sitemap))",(url,h,family,source,intended,stamp,stamp,int(sitemap)))
        else:
            self.write("INSERT INTO urls(url,url_hash,family,source,intended,first_seen,last_seen,in_sitemap) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(url_hash) DO UPDATE SET last_seen=excluded.last_seen,in_sitemap=max(in_sitemap,excluded.in_sitemap)",(url,h,family,source,intended,stamp,stamp,int(sitemap)))
        return self.one("SELECT id FROM urls WHERE url_hash=?",(h,))["id"]
    def issue(self,uid,code,severity,evidence,action):
        old=self.one("SELECT first_seen FROM issues WHERE url_id=? AND code=?",(uid,code))
        self.upsert("issues",{"url_id":uid,"code":code},{"severity":severity,"evidence":evidence[:4000],"action":action[:4000],"first_seen":old["first_seen"] if old else now(),"last_seen":now(),"state":"open"})
    def lock(self):
        if self.mysql:
            return self.one("SELECT GET_LOCK('uncodemy_guardian_worker',0) AS acquired")["acquired"]==1
        return True

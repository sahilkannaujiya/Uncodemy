import csv,io,secrets,html, json
from fastapi import FastAPI,Depends,HTTPException,Query
from fastapi.security import HTTPBasic,HTTPBasicCredentials
from fastapi.responses import HTMLResponse,StreamingResponse,JSONResponse
from .config import env
from .db import DB
from .report import summary,ISSUE_SQL,safe_cell
app=FastAPI(title="Uncodemy SEO Guardian",docs_url=None,redoc_url=None,openapi_url=None)
security=HTTPBasic()
def auth(c:HTTPBasicCredentials=Depends(security)):
    user=env("DASHBOARD_USER","admin");pwd=env("DASHBOARD_PASSWORD")
    if len(pwd)<12 or pwd.startswith("CHANGE_"):raise HTTPException(503,"Configure a strong DASHBOARD_PASSWORD")
    if not (secrets.compare_digest(c.username.encode(),user.encode()) and secrets.compare_digest(c.password.encode(),pwd.encode())):raise HTTPException(401,"Unauthorized",headers={"WWW-Authenticate":"Basic"})
def db():
    d=DB()
    try:yield d
    finally:d.close()
def esc(s):return html.escape(str(s if s is not None else "—"))
@app.middleware("http")
async def security_headers(request,call_next):
    response=await call_next(request)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'","Referrer-Policy":"no-referrer"})
    return response
@app.get("/health")
def health():return {"service":"guardian","status":"up"}
@app.get("/api/summary",dependencies=[Depends(auth)])
def api_summary(d=Depends(db)):return summary(d)
@app.get("/issues.csv",dependencies=[Depends(auth)])
def download(d=Depends(db)):
    rows=d.rows(ISSUE_SQL);f=io.StringIO();w=csv.writer(f)
    cols=["url","family","severity","code","evidence","action","first_seen","last_seen"];w.writerow(cols)
    for r in rows:w.writerow([safe_cell(r.get(c)) for c in cols])
    return StreamingResponse(iter([f.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=guardian-issues.csv"})
@app.get("/",response_class=HTMLResponse,dependencies=[Depends(auth)])
def dashboard(q:str="",severity:str="",family:str="",page:int=Query(1,ge=1,le=100000),d=Depends(db)):
    s=summary(d);counts=s["issue_counts"];latest=s["latest_run"]
    cond=["i.state='open'"];params=[]
    for name,value in [("i.severity",severity),("u.family",family)]:
        if value:cond.append(name+"=?");params.append(value)
    if q:cond.append("u.url LIKE ?");params.append("%"+q[:250]+"%")
    where=" AND ".join(cond)
    total=d.one("SELECT COUNT(*) AS n FROM issues i JOIN urls u ON u.id=i.url_id WHERE "+where,params)["n"]
    rows=d.rows("SELECT u.url,u.family,i.severity,i.code,i.evidence,i.action,i.last_seen FROM issues i JOIN urls u ON u.id=i.url_id WHERE "+where+" ORDER BY i.severity,i.last_seen DESC LIMIT ? OFFSET ?",[*params,50,(page-1)*50])
    fam=d.rows("SELECT family,COUNT(*) AS n,SUM(CASE WHEN last_scan IS NOT NULL THEN 1 ELSE 0 END) AS checked FROM urls GROUP BY family ORDER BY n DESC")
    perf=d.rows("SELECT day,clicks,impressions,position FROM property_performance ORDER BY day DESC LIMIT 14")[::-1]
    cap=max([float(x["clicks"]) for x in perf]+[1])
    cards=[("URL inventory",s["inventory"],"Tracked active + historical"),("Scanned in 24 hours",s["scanned_24h"],"Attempted; see fetch outcomes"),("Critical findings",counts.get("P0",0),"Open P0 issues"),("GSC inspected",s["ever_inspected"],"At least one stored observation")]
    stats="".join(f'<div class="metric"><span>{esc(a)}</span><strong>{b:,}</strong><small>{esc(c)}</small></div>' for a,b,c in cards)
    bars="".join(f'<div class="barrow"><span>{esc(x["family"])}</span><div class="track"><div style="width:{(x["checked"] or 0)/max(x["n"],1)*100:.1f}%"></div></div><b>{x["checked"] or 0:,} / {x["n"]:,}</b></div>' for x in fam)
    chart="".join(f'<div class="day"><div class="stick" style="height:{max(3,float(x["clicks"])/cap*110):.0f}px"></div><b>{float(x["clicks"]):,.0f}</b><small>{esc(str(x["day"])[5:])}</small></div>' for x in perf)
    issues="".join(f'<tr><td><span class="sev {esc(r["severity"])}">{esc(r["severity"])}</span></td><td><b>{esc(r["code"])}</b><div class="url">{esc(r["url"])}</div><small>{esc(r["family"])} · {esc(r["last_seen"])}</small></td><td>{esc(r["evidence"])}</td><td>{esc(r["action"])}</td></tr>' for r in rows) or '<tr><td colspan="4">No open findings for this filter. Unscanned URLs are not verified healthy.</td></tr>'
    from urllib.parse import urlencode
    def nav(k):return "?"+urlencode({"q":q,"severity":severity,"family":family,"page":k})
    pages=f'<a href="{esc(nav(max(1,page-1)))}">Previous</a> · Page {page} · {total:,} findings · <a href="{esc(nav(page+1))}">Next</a>'
    status=esc(latest["state"] if latest else "Not yet scanned");note=esc(latest["note"] if latest else "Import complete; live verification pending")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Uncodemy SEO Guardian</title><style>
*{{box-sizing:border-box}}body{{font:15px/1.5 system-ui,sans-serif;background:#f4f6fa;color:#17253e;margin:0}}header{{background:#142740;color:white;padding:24px max(24px,calc((100% - 1250px)/2));display:flex;justify-content:space-between;align-items:center;gap:18px}}header h1{{font-size:23px;margin:0}}header p{{margin:0;color:#b9c9dc}}main{{max-width:1250px;margin:auto;padding:28px 24px 60px}}h2{{font-size:20px;margin:0 0 14px}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}}.metric,.panel{{background:white;border:1px solid #dfe5ed;border-radius:12px;padding:20px}}.metric span,.metric small{{display:block;color:#56687e}}.metric strong{{font-size:32px;display:block;letter-spacing:-1px;margin:7px 0}}.status{{margin:18px 0;background:#eef5fc;border-left:4px solid #306b9c;padding:14px 16px}}.cols{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-bottom:18px}}.barrow{{display:grid;grid-template-columns:115px 1fr 105px;gap:8px;align-items:center;margin:10px 0}}.track{{height:9px;background:#e7edf5;border-radius:10px;overflow:hidden}}.track div{{height:100%;background:#168570;border-radius:10px}}.barrow b{{font-size:12px;text-align:right}}.chart{{display:flex;align-items:end;gap:6px;overflow:auto;min-height:160px}}.day{{min-width:28px;flex:1;text-align:center;font-size:10px}}.stick{{background:#4677aa;border-radius:5px 5px 0 0;width:75%;margin:auto}}.day small,.day b{{display:block}}form{{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0 20px}}input,select,button,a.btn{{font:inherit;border:1px solid #b7c6d4;border-radius:7px;padding:9px 12px;background:white;color:#17253e}}input{{min-width:120px;flex:1}}button,a.btn{{background:#1f527f;color:white;cursor:pointer;text-decoration:none}}header a.btn{{background:#fff;color:#142740;white-space:nowrap}}.tablewrap{{overflow:auto}}table{{border-collapse:collapse;width:100%;min-width:800px;table-layout:fixed}}td,th{{text-align:left;padding:12px 10px;border-bottom:1px solid #e2e8f0;vertical-align:top;overflow-wrap:anywhere}}th{{background:#f4f7fb;color:#536477;font-size:13px}}th:first-child{{width:70px}}th:nth-child(2){{width:31%}}td small{{color:#607086}}.sev{{font-weight:700;border-radius:5px;padding:4px 9px;background:#edf3fa}}.P0{{color:#a92628;background:#fce4e4}}.P1{{color:#975d00;background:#fff1cd}}.P2{{color:#305e80}}.url{{margin:5px 0;color:#355d86;font-size:13px}}.foot{{margin-top:18px;color:#617084}}a{{color:#245d96}}@media(max-width:850px){{.metrics{{grid-template-columns:repeat(2,1fr)}}.cols{{grid-template-columns:1fr}}}}@media(max-width:450px){{main{{padding:16px 10px}}header{{padding:15px;flex-wrap:wrap}}.metric{{padding:12px}}.metric strong{{font-size:24px}}}}
</style></head><body><header><div><h1>Uncodemy SEO Guardian</h1><p>CEO dashboard · read-only monitoring</p></div><a class="btn" href="/issues.csv">Export developer tasks</a></header><main><div class="metrics">{stats}</div><div class="status"><b>Last run: {status}</b> · {note}<br><small>As of {esc(s["as_of"])}. No automatic website modifications.</small></div><div class="cols"><section class="panel"><h2>Coverage by URL family</h2>{bars or "No URLs imported."}</section><section class="panel"><h2>Google organic clicks</h2><div class="chart">{chart or "No verified property performance imported yet."}</div><small>Final Search Console data, up to 14 days; missing dates are not zero.</small></section></div><section class="panel"><h2>Developer corrective actions</h2><form action="/" method="get"><input name="q" placeholder="Filter URL" value="{esc(q)}"><select name="severity"><option value="">All priorities</option>{"".join(f'<option {"selected" if severity==v else ""} value="{v}">{v}</option>' for v in ("P0","P1","P2"))}</select><select name="family"><option value="">All sections</option>{"".join(f'<option {"selected" if family==x["family"] else ""} value="{esc(x["family"])}">{esc(x["family"])}</option>' for x in fam)}</select><button>Apply filters</button></form><div class="tablewrap"><table><thead><tr><th>Priority</th><th>URL and issue</th><th>Evidence</th><th>Developer action</th></tr></thead><tbody>{issues}</tbody></table></div><p>{pages}</p></section><p class="foot">Risk findings are triage signals, not Google's spam judgments. Coverage includes failed attempts; investigate incomplete runs.</p></main></body></html>"""

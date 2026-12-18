import csv, json, ssl, smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone
from .config import REPORT_DIR,env
from .db import now
def summary(db):
    total=db.one("SELECT COUNT(*) AS n FROM urls")["n"]
    scanned=db.one("SELECT COUNT(*) AS n FROM urls WHERE last_scan IS NOT NULL")["n"]
    inspected=db.one("SELECT COUNT(*) AS n FROM urls WHERE last_inspection IS NOT NULL")["n"]
    cutoff=(datetime.now(timezone.utc)-timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    recent=db.one("SELECT COUNT(*) AS n FROM urls WHERE last_scan>=?",(cutoff,))["n"]
    issues=db.rows("SELECT severity,COUNT(*) AS n FROM issues WHERE state='open' GROUP BY severity")
    counts={x["severity"]:x["n"] for x in issues}
    latest=db.one("SELECT * FROM runs ORDER BY started DESC LIMIT 1")
    return {"inventory":total,"ever_scanned":scanned,"scanned_24h":recent,"ever_inspected":inspected,"issue_counts":counts,"latest_run":latest,"as_of":now()}
ISSUE_SQL="SELECT u.url,u.family,i.severity,i.code,i.evidence,i.action,i.first_seen,i.last_seen FROM issues i JOIN urls u ON u.id=i.url_id WHERE i.state='open' ORDER BY i.severity,i.last_seen DESC"
def safe_cell(s):
    s=str(s if s is not None else "")
    return "'"+s if s.lstrip().startswith(("=","+","-","@")) or s.startswith(("\t","\r")) else s
def write_report(db,run_id):
    REPORT_DIR.mkdir(parents=True,exist_ok=True)
    s=summary(db); base=REPORT_DIR/("daily-"+run_id)
    base.with_suffix(".json").write_text(json.dumps(s,indent=2,default=str),encoding="utf-8")
    issues=db.rows(ISSUE_SQL)
    with base.with_suffix(".csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);cols=["url","family","severity","code","evidence","action","first_seen","last_seen"];w.writerow(cols)
        for r in issues:w.writerow([safe_cell(r.get(c)) for c in cols])
    lines=[f"Uncodemy SEO Guardian | {s['as_of']}",f"Inventory {s['inventory']}; scanned in last 24 hours {s['scanned_24h']}; ever inspected by GSC {s['ever_inspected']}",f"Open issue counts: {s['issue_counts']}",f"Run: {s['latest_run']}","P0 issues:"]+[f"{r['code']}: {r['url']} | {r['action']}" for r in issues if r["severity"]=="P0"][:25]
    if env("SMTP_HOST") and env("ALERT_TO") and env("ALERT_FROM"):
        msg=EmailMessage();msg["Subject"]="Uncodemy SEO Guardian daily digest";msg["From"]=env("ALERT_FROM");msg["To"]=env("ALERT_TO");msg.set_content("\n".join(lines))
        with smtplib.SMTP(env("SMTP_HOST"),int(env("SMTP_PORT","587")),timeout=20) as c:
            c.ehlo();c.starttls(context=ssl.create_default_context());c.ehlo()
            if env("SMTP_USER"):c.login(env("SMTP_USER"),env("SMTP_PASSWORD"))
            c.send_message(msg)
    return s

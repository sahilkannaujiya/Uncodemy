import argparse, json, time, uuid, logging, os, hashlib
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from .db import DB,now
from .config import enabled,number,env,ROOT
from .ingest import seed,import_csv
from .crawler import Crawler,scan
from .urls import family,normalize,discoverable
from .rules import apply,duplicates
from .report import write_report
from .gsc import GSC,sync_recent,sync_day,rotate_inspections,performance_alerts
from .ai import review
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
def run(db):
    if not enabled("WORKER_ENABLED"):raise RuntimeError("WORKER_ENABLED=1 required for network monitoring")
    if not db.lock():raise RuntimeError("Another worker holds database lock")
    rid=str(uuid.uuid4()); db.write("INSERT INTO runs(id,started,state,note) VALUES(?,?,?,?)",(rid,now(),"running",""));db.commit()
    attempted=fetched=found=0; notes=[];state="complete"
    try:
        c=Crawler()
        try:
            found,complete=c.discover_sitemaps(db)
            if not complete:notes.append("Sitemap discovery incomplete")
            cap=min(number("MAX_SCAN_URLS",20000),number("MAX_PAGES_PER_RUN",20000))
            rows=db.rows("SELECT * FROM urls ORDER BY CASE WHEN last_scan IS NULL THEN 0 ELSE 1 END,last_scan,id LIMIT ?",(cap,))
            inventory_total=db.one("SELECT COUNT(*) AS n FROM urls")["n"]
            for u in rows:
                r,links=scan(c,u["url"]); attempted+=1; fetched+=int(r["http_status"] is not None)
                db.write("INSERT INTO scans(url_id,run_id,scanned,"+",".join(r)+") VALUES("+",".join(["?"]*(3+len(r)))+")",(u["id"],rid,now(),*r.values()))
                db.write("UPDATE urls SET last_scan=? WHERE id=?",(now(),u["id"]))
                apply(db,u,r)
                for x in links[:500]:
                    if inventory_total>=number("MAX_DISCOVERY_URLS",100000): notes.append("Link discovery cap reached") if "Link discovery cap reached" not in notes else None;break
                    before=db.one("SELECT id FROM urls WHERE url_hash=?",( hashlib.sha256(x.encode()).hexdigest(),))
                    db.inventory(x,"internal_link",family(x));inventory_total+=int(before is None)
                db.commit()
            if attempted<db.one("SELECT COUNT(*) AS n FROM urls")["n"]:notes.append("Inventory exceeds this run's attempted URLs; newly discovered or queued")
            if fetched<attempted:notes.append(f"{attempted-fetched} unverified fetches")
            duplicates(db)
            try: notes.append(f"AI reviewed {review(db)} public excerpts")
            except Exception as e: notes.append("AI review error: "+str(e)[:300])
        finally:c.close()
        if enabled("GSC_ENABLED"):
            try:
                g=GSC();sync_recent(db,g);notes.append(f"GSC inspected {rotate_inspections(db,g)} URLs");notes.append(f"GSC visibility alerts {performance_alerts(db)}")
            except Exception as e:notes.append("GSC error: "+str(e)[:300])
        else:notes.append("GSC integration disabled")
        if any("incomplete" in n or "unverified" in n or "error" in n or "queued" in n for n in notes):state="partial"
    except Exception as e:
        db.rollback(); state="failed";notes.append(str(e)[:600]);logging.exception("Run failed")
    finally:
        db.write("UPDATE runs SET ended=?,state=?,discovered=?,attempted=?,fetched=?,note=? WHERE id=?",(now(),state,found,attempted,fetched,"; ".join(notes),rid));db.commit()
        try:logging.info("Report %s",write_report(db,rid))
        except Exception:logging.exception("Report or email failure")
        if db.mysql:db.write("SELECT RELEASE_LOCK('uncodemy_guardian_worker')");db.commit()
    return state
def main():
    p=argparse.ArgumentParser();p.add_argument("command",choices=["init","seed","import","scan","scheduler","backfill","report"]);p.add_argument("--file");p.add_argument("--start");p.add_argument("--end")
    a=p.parse_args()
    if a.command=="scheduler":
        while True:
            started=time.monotonic()
            try:
                d=DB();d.init()
                if enabled("WORKER_ENABLED"):run(d)
                else:logging.info("Worker disabled; set WORKER_ENABLED=1 after staging validation.")
            except Exception:logging.exception("Worker cycle failed")
            finally:
                try:d.close()
                except Exception:pass
            # Daily, fixed nonoverlapping interval from start of next job after current completes.
            time.sleep(max(60,86400-(time.monotonic()-started)))
    d=DB();d.init()
    try:
        if a.command=="seed":seed(d)
        elif a.command=="import":print(import_csv(d,Path(a.file)))
        elif a.command=="scan":run(d)
        elif a.command=="report":print(write_report(d,"manual-"+str(uuid.uuid4())))
        elif a.command=="backfill":
            if not enabled("GSC_ENABLED"):raise RuntimeError("GSC_ENABLED=1 required")
            if not d.lock():raise RuntimeError("Worker active")
            g=GSC();day=date.fromisoformat(a.start);end=date.fromisoformat(a.end)
            if (end-day).days>500 or end<day:raise ValueError("Invalid range")
            while day<=end:
                sync_day(d,g,str(day));day+=timedelta(days=1)
    finally:d.close()
if __name__=="__main__":main()

"""Read-only GSC, with conservative per-property quota and explicit missing-data semantics."""
import json,time
from datetime import date, timedelta, datetime, timezone
from zoneinfo import ZoneInfo
from urllib.parse import quote
from .config import PROPERTY, env, enabled, number
from .db import now
from .urls import normalize, family
class GSC:
    def __init__(self):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        creds,_=google.auth.default(scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
        self.client=AuthorizedSession(creds)
    def post(self,url,payload):
        # Avoid retrying inspection calls invisibly; worker quota counts attempted requests.
        r=self.client.post(url,json=payload,timeout=35)
        if r.status_code in (429,403): raise RuntimeError(f"GSC permission or quota HTTP {r.status_code}")
        r.raise_for_status()
        return r.json()
    def search(self,day,dims,start=0):
        return self.post("https://www.googleapis.com/webmasters/v3/sites/"+quote(PROPERTY,safe="")+"/searchAnalytics/query",{"startDate":day,"endDate":day,"dimensions":dims,"type":"web","dataState":"final","rowLimit":25000,"startRow":start})
    def inspect(self,url):
        return self.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",{"inspectionUrl":url,"siteUrl":PROPERTY,"languageCode":"en-US"})
def sync_day(db,gsc,day):
    db.upsert("ingestion",{"day":day},{"state":"running","rows_read":0,"checked":now()});db.commit()
    total=0; complete=False
    try:
        for offset in (0,25000):
            rows=gsc.search(day,["page"],offset).get("rows",[])
            for r in rows:
                u=normalize(r["keys"][0])
                if not u: continue
                uid=db.inventory(u,"gsc",family(u))
                db.upsert("performance",{"url_id":uid,"day":day},{k:float(r[k]) for k in ("clicks","impressions","ctr","position")})
            total+=len(rows);db.commit()
            if len(rows)<25000: complete=True;break
        agg=gsc.search(day,[]).get("rows",[])
        if agg:db.upsert("property_performance",{"day":day},{k:float(agg[0][k]) for k in ("clicks","impressions","ctr","position")})
        db.upsert("ingestion",{"day":day},{"state":"returned_rows" if complete else "row_cap","rows_read":total,"checked":now()});db.commit()
    except Exception:
        db.upsert("ingestion",{"day":day},{"state":"partial_error","rows_read":total,"checked":now()});db.commit();raise
def sync_recent(db,gsc,days=3):
    latest=datetime.now(ZoneInfo("America/Los_Angeles")).date()-timedelta(days=3)
    for i in range(days-1,-1,-1):sync_day(db,gsc,str(latest-timedelta(days=i)))
def rotate_inspections(db,gsc):
    day=datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    quota=db.one("SELECT attempts FROM quota WHERE quota_day=?",(day,))
    remaining=max(0,min(2000,number("GSC_INSPECTION_DAILY",1800))-(quota["attempts"] if quota else 0))
    rows=db.rows("SELECT * FROM urls ORDER BY CASE WHEN last_inspection IS NULL THEN 0 ELSE 1 END,last_inspection,id LIMIT ?",(remaining,))
    count=0
    for u in rows:
        old=db.one("SELECT attempts FROM quota WHERE quota_day=?",(day,))
        db.upsert("quota",{"quota_day":day},{"attempts":(old["attempts"] if old else 0)+1});db.commit()
        try:
            payload=gsc.inspect(u["url"]);s=payload.get("inspectionResult",{}).get("indexStatusResult",{})
            db.write("INSERT INTO inspections(url_id,checked,verdict,coverage,last_google_crawl,fetch_state,robots_state,google_canonical,declared_canonical,json_payload,error) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(u["id"],now(),s.get("verdict"),s.get("coverageState"),s.get("lastCrawlTime"),s.get("pageFetchState"),s.get("robotsTxtState"),s.get("googleCanonical"),s.get("userCanonical"),json.dumps(payload),None))
            db.write("UPDATE urls SET last_inspection=? WHERE id=?",(now(),u["id"]))
            flagged=u["intended"]=="deleted" and s.get("verdict")=="PASS"
            if flagged:db.issue(u["id"],"DELETED_INDEXED","P1",str(s.get("lastCrawlTime"))+"; "+str(s.get("coverageState")),"Verify live 404/410 and let Google re-crawl; compare last crawl timestamp.")
            elif s.get("verdict") in ("PASS","FAIL","NEUTRAL"):db.write("UPDATE issues SET state='resolved' WHERE url_id=? AND code='DELETED_INDEXED'",(u["id"],))
            count+=1;db.commit()
        except Exception as e:
            db.write("INSERT INTO inspections(url_id,checked,error) VALUES(?,?,?)",(u["id"],now(),str(e)[:600]));db.commit()
            if "quota" in str(e) or "403" in str(e):break
            time.sleep(2)
        time.sleep(0.25)
    return count
def performance_alerts(db):
    # Compare two finalized seven-day periods. Missing page rows are unknown, not zero.
    end=datetime.now(ZoneInfo("America/Los_Angeles")).date()-timedelta(days=3)
    start=end-timedelta(days=13); mid=end-timedelta(days=6); prior_end=mid-timedelta(days=1)
    days=db.rows("SELECT day,state FROM ingestion WHERE day>=? AND day<=?",(str(start),str(end)))
    if len(days)!=14 or any(r["state"]!="returned_rows" for r in days):return 0
    rows=db.rows("SELECT p.url_id,u.url,u.family,SUM(CASE WHEN day<? THEN clicks ELSE 0 END) AS c1,SUM(CASE WHEN day>=? THEN clicks ELSE 0 END) AS c2,SUM(CASE WHEN day<? THEN impressions ELSE 0 END) AS i1,SUM(CASE WHEN day>=? THEN impressions ELSE 0 END) AS i2,SUM(CASE WHEN day<? THEN position*impressions ELSE 0 END) AS p1,SUM(CASE WHEN day>=? THEN position*impressions ELSE 0 END) AS p2,COUNT(CASE WHEN day<? THEN 1 END) AS n1,COUNT(CASE WHEN day>=? THEN 1 END) AS n2 FROM performance p JOIN urls u ON u.id=p.url_id WHERE day>=? AND day<=? GROUP BY p.url_id,u.url,u.family",(str(mid),)*8+(str(start),str(end)))
    n=0
    for r in rows:
        if min(r["n1"],r["n2"])<7 or r["i1"]<100 or r["i2"]<=0:continue
        a=float(r["p1"])/float(r["i1"]);b=float(r["p2"])/float(r["i2"])
        loss=r["c1"]>=10 and r["c2"]<=r["c1"]*.65
        if loss or b-a>=5:
            db.issue(r["url_id"],"GSC_VISIBILITY_DROP","P1",f"Final 7d vs prior 7d: clicks {r['c1']}→{r['c2']}, weighted position {a:.1f}→{b:.1f}","Inspect indexing, canonical, query mix and actual content changes; compare seasonality and conversion data. No causal penalty attribution.");n+=1
        else:db.write("UPDATE issues SET state='resolved' WHERE url_id=? AND code='GSC_VISIBILITY_DROP'",(r["url_id"],))
    db.commit();return n

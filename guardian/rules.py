from .urls import normalize
from .db import now
def evaluate(url,r):
    out=[]
    def add(code,sev,ev,action):out.append((code,sev,ev,action))
    status=r["http_status"]
    if r["error"]:
        add("FETCH_UNVERIFIED","P1",r["error"],"Confirm robots, network, WAF and timeout; retry. Do not classify as deleted.")
        return out
    if status>=500 or status==429:add("SERVER_FAILURE","P0",f"HTTP {status}","Check server/CDN logs and load; correct service failure before re-crawl.")
    if r["removed"] and status==200:add("SOFT_REMOVAL","P0","Removal text with HTTP 200","Return HTTP 410 or 404 at origin and CDN; remove from sitemap/internal links; retest GET.")
    if url["intended"]=="deleted" and status not in (404,410):add("DELETED_URL_LIVE","P0",f"Intended deleted; HTTP {status} => {r['final_url']}","Confirm intended state; return 404/410 unless an equivalent approved redirect exists.")
    if url["intended"]=="active" and (status!=200 or r["final_url"]!=url["url"]):add("ACTIVE_NOT_200","P0",f"HTTP {status}; destination {r['final_url']}","Confirm approved canonical route or restore functional page.")
    if url["in_sitemap"] and (status!=200 or r["removed"] or not r["indexable"] or r["final_url"]!=url["url"]):add("SITEMAP_CONFLICT","P1",f"Sitemap member, HTTP {status}, indexable {r['indexable']}, final {r['final_url']}","Keep only live, preferred, indexable URLs in the sitemap; verify route metadata.")
    if status==200 and not r["removed"]:
        if not r["title"]:add("NO_TITLE","P2","No HTML title observed","Add descriptive unique title; verify SSR if JS-rendered.")
        if r["word_count"]<100 and url["family"] in ("blog","course","interview","tutorial"):add("THIN_OR_UNRENDERED","P1",f"{r['word_count']} main-text words","Review rendered page, original value and usefulness; word count is a heuristic, not spam proof.")
        if r["canonical"] and normalize(r["canonical"])!=normalize(r["final_url"]):add("CANONICAL_REVIEW","P1",f"Declared {r['canonical']}, fetched {r['final_url']}","Check preferred page and topical equivalence; do not overwrite automatically.")
        if url["intended"]=="historical_review":add("HISTORICAL_CONTENT_LIVE","P1","Historical URL still serves non-removal content","Confirm whether retained intentionally, compare to source records and assess originality.")
        if url["intended"]=="active" and not r["indexable"]:add("ACTIVE_NOINDEX","P0",r["robots"],"Verify intended indexing directive; remove accidental noindex after review.")
    return out
def apply(db,url,r):
    # Reconcile only deterministic checks after a successful observation.
    checks=("FETCH_UNVERIFIED","SERVER_FAILURE","SOFT_REMOVAL","DELETED_URL_LIVE","ACTIVE_NOT_200","SITEMAP_CONFLICT","NO_TITLE","THIN_OR_UNRENDERED","CANONICAL_REVIEW","HISTORICAL_CONTENT_LIVE","ACTIVE_NOINDEX")
    found=evaluate(url,r)
    seen={x[0] for x in found}
    for code,sev,ev,act in found:db.issue(url["id"],code,sev,ev,act)
    if not r["error"]:
        for code in checks:
            if code not in seen:db.write("UPDATE issues SET state='resolved',last_seen=? WHERE url_id=? AND code=? AND state='open'",(now(),url["id"],code))
def duplicates(db):
    # Latest successful scan only; detect exact main-content duplicates, not plagiarism.
    rows=db.rows("SELECT s.url_id,s.content_hash,s.simhash,s.word_count,u.url,u.family FROM scans s JOIN urls u ON u.id=s.url_id JOIN (SELECT url_id,MAX(id) AS latest FROM scans GROUP BY url_id) x ON s.id=x.latest WHERE s.http_status=200 AND s.removed=0 AND s.word_count>=100")
    groups={}
    for r in rows:groups.setdefault(r["content_hash"],[]).append(r)
    active=set()
    for g in groups.values():
        if len(g)<2:continue
        for r in g:
            others=[x["url"] for x in g if x["url_id"]!=r["url_id"]][:5]
            db.issue(r["url_id"],"EXACT_DUPLICATE","P1","Same extracted main-content hash: "+", ".join(others),"Compare canonical intent and meaningful differences; consolidate genuinely equivalent pages after review."); active.add(r["url_id"])
    # Near duplicates: four 16-bit bands, Hamming <=3. Limit bucket comparisons.
    buckets={}; pairs={}
    for r in rows:
        if not r["simhash"]:continue
        h=int(r["simhash"],16)
        for k in range(4):
            b=(r["family"],k,(h>>(16*k))&65535)
            prior=buckets.setdefault(b,[])
            for o in prior[:100]:
                if o["content_hash"]==r["content_hash"]:continue
                if (int(o["simhash"],16)^h).bit_count()<=3:
                    pairs.setdefault(r["url_id"],o["url"]);pairs.setdefault(o["url_id"],r["url"])
            prior.append(r)
    for uid,other in pairs.items():db.issue(uid,"NEAR_DUPLICATE","P1","SimHash similarity to "+other,"Compare original useful content and location-specific claims; human review required.")
    for row in rows:
        for code,ids in [("EXACT_DUPLICATE",active),("NEAR_DUPLICATE",pairs)]:
            if row["url_id"] not in ids:db.write("UPDATE issues SET state='resolved' WHERE url_id=? AND code=?",(row["url_id"],code))
    db.commit()

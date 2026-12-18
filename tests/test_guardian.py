import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from guardian.db import DB,now
from guardian.urls import normalize,family
from guardian.crawler import parse, Crawler,scan
from guardian.rules import evaluate,apply,duplicates
from guardian.ingest import seed
from guardian.report import summary
from guardian.gsc import sync_day,performance_alerts
class GuardianTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.db=DB(Path(self.temp.name)/"test.db");self.db.init()
    def tearDown(self):self.db.close();self.temp.cleanup()
    def test_url_variants_and_block(self):
        self.assertEqual(normalize("https://uncodemy.com/blog/A/?x=1#fragment"),"https://uncodemy.com/blog/A/?x=1")
        self.assertIsNone(normalize("https://uncodemy.com.evil.com/blog/x"))
        self.assertIsNone(normalize("https://uncodemy.com@evil.com/"))
        self.assertIsNone(normalize("https://uncodemy.com:8888/"))
    def test_soft_removal(self):
        u="https://uncodemy.com/blog/old";r,_=parse(u,200,{"content-type":"text/html"},b"<html><title>Article Removed</title><main>410 This article has been removed</main></html>",u)
        codes=[v[0] for v in evaluate({"url":u,"family":"blog","intended":"deleted","in_sitemap":1},r)]
        self.assertIn("SOFT_REMOVAL",codes);self.assertIn("DELETED_URL_LIVE",codes);self.assertIn("SITEMAP_CONFLICT",codes)
    def test_deleted_real_410(self):
        u="https://uncodemy.com/blog/old";r,_=parse(u,410,{"content-type":"text/html"},b"<html><title>Article Removed</title></html>",u)
        self.assertNotIn("SOFT_REMOVAL",[v[0] for v in evaluate({"url":u,"family":"blog","intended":"deleted","in_sitemap":0},r)])
    def test_seed_merge(self):
        seed(self.db);seed(self.db)
        self.assertEqual(summary(self.db)["inventory"],5156)
        self.assertEqual(summary(self.db)["ever_scanned"],0)
    def test_redirect_and_robots(self):
        def handler(req):
            if req.url.path=="/robots.txt":return httpx.Response(200,text="User-agent: *\nDisallow: /secret")
            if req.url.path=="/blog/old":return httpx.Response(301,headers={"location":"/blog/new"})
            return httpx.Response(200,headers={"content-type":"text/html"},text="<html><title>New Article</title><main>New article text.</main></html>")
        c=Crawler(httpx.MockTransport(handler),safety_check=False);c.delay=0
        try:
            r,_=scan(c,"https://uncodemy.com/blog/old");self.assertEqual(r["final_url"],"https://uncodemy.com/blog/new")
            r,_=scan(c,"https://uncodemy.com/secret");self.assertIsNone(r["http_status"]);self.assertIn("robots",r["error"])
        finally:c.close()
    def test_issues_resolve_after_verified_fix(self):
        u="https://uncodemy.com/blog/old";i=self.db.inventory(u,"test","blog","deleted")
        row=self.db.one("SELECT * FROM urls WHERE id=?",(i,))
        a,_=parse(u,200,{"content-type":"text/html"},b"<html><title>Article Removed</title></html>",u);apply(self.db,row,a)
        self.assertEqual(self.db.one("SELECT state FROM issues WHERE code='SOFT_REMOVAL'")["state"],"open")
        b,_=parse(u,410,{"content-type":"text/html"},b"<html><title>Article Removed</title></html>",u);apply(self.db,row,b)
        self.assertEqual(self.db.one("SELECT state FROM issues WHERE code='SOFT_REMOVAL'")["state"],"resolved")
    def test_gsc_mock(self):
        class Fake:
            def search(self,day,dims,start=0):
                row={"clicks":3,"impressions":25,"ctr":.12,"position":6.2}
                if dims:row["keys"]=["https://uncodemy.com/course/example"]
                return {"rows":[row]}
        sync_day(self.db,Fake(),"2026-12-01")
        self.assertEqual(self.db.one("SELECT clicks FROM performance")["clicks"],3)
        self.assertEqual(self.db.one("SELECT state FROM ingestion")["state"],"returned_rows")
    def test_duplicate(self):
        u1="https://uncodemy.com/blog/a";u2="https://uncodemy.com/blog/b";rid="test"
        self.db.write("INSERT INTO runs(id,started,state) VALUES(?,?,?)",(rid,now(),"complete"))
        for u in (u1,u2):
            uid=self.db.inventory(u,"test","blog")
            r,_=parse(u,200,{"content-type":"text/html"},("<html><title>Test</title><main>"+("meaningful test content " * 50)+"</main></html>").encode(),u)
            r["elapsed_ms"]=10
            self.db.write("INSERT INTO scans(url_id,run_id,scanned,"+",".join(r)+") VALUES("+",".join(["?"]*(3+len(r)))+")",(uid,rid,now(),*r.values()))
        duplicates(self.db)
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM issues WHERE code='EXACT_DUPLICATE'")["n"],2)
if __name__=="__main__":unittest.main()

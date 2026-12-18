import os,tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from guardian.db import DB
from guardian.report import write_report
from guardian.web import app
from guardian.worker import run
class ServiceTest(unittest.TestCase):
    def test_dashboard_auth_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"fixture.db"
            db=DB(path);db.init()
            uid=db.inventory("https://uncodemy.com/blog/example","fixture","blog","deleted")
            db.issue(uid,"SOFT_REMOVAL","P0","HTTP 200 removal","Return 410");db.commit()
            with patch("guardian.report.REPORT_DIR",Path(td)/"reports"):
                s=write_report(db,"fixture")
                self.assertEqual(s["issue_counts"]["P0"],1)
                self.assertTrue((Path(td)/"reports/daily-fixture.csv").exists())
            db.close()
            with patch.dict(os.environ,{"SQLITE_PATH":str(path),"DB_HOST":"","DASHBOARD_PASSWORD":"local-test-very-long-password"}):
                c=TestClient(app)
                self.assertEqual(c.get("/").status_code,401)
                auth=("admin","local-test-very-long-password")
                r=c.get("/",auth=auth);self.assertEqual(r.status_code,200);self.assertIn("SOFT_REMOVAL",r.text)
                self.assertEqual(c.get("/api/summary",auth=auth).json()["inventory"],1)
                self.assertIn("Return 410",c.get("/issues.csv",auth=auth).text)
    def test_worker_mock_cycle(self):
        with tempfile.TemporaryDirectory() as td:
            db=DB(Path(td)/"fixture.db");db.init()
            db.inventory("https://uncodemy.com/blog/old","fixture","blog","deleted");db.commit()
            class FakeCrawler:
                def discover_sitemaps(self,d):return 0,True
                def close(self):pass
            r=dict(http_status=410,final_url="https://uncodemy.com/blog/old",title="Gone",canonical="",robots="",word_count=0,content_hash=None,simhash=None,h1_count=0,internal_links=0,removed=1,content_sample="",indexable=0,error=None,elapsed_ms=1)
            with patch.dict(os.environ,{"WORKER_ENABLED":"1","GSC_ENABLED":"0","AI_ENABLED":"0"}),patch("guardian.worker.Crawler",FakeCrawler),patch("guardian.worker.scan",return_value=(r,[])),patch("guardian.report.REPORT_DIR",Path(td)/"reports"):
                self.assertEqual(run(db),"complete")
                self.assertEqual(db.one("SELECT COUNT(*) AS n FROM scans")["n"],1)
                self.assertEqual(db.one("SELECT fetched FROM runs")["fetched"],1)
                self.assertEqual(len(list((Path(td)/"reports").glob("*.csv"))),1)
            db.close()
if __name__=="__main__":unittest.main()

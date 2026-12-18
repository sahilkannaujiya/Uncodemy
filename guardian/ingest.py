import csv
from .config import ROOT
from .db import now
from .urls import normalize,family
def import_csv(db,path,mode="review"):
    n=0
    with open(path,encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            u=normalize(r.get("URL") or r.get("url") or r.get("Requested URL"))
            if not u:continue
            intended=r.get("intended",mode)
            if intended not in ("active","deleted","review","historical_review"): raise ValueError("Invalid intended state")
            uid=db.inventory(u,"csv:"+path.name[:65],family(u),intended)
            if "intended" in r and r["intended"]:db.write("UPDATE urls SET intended=? WHERE id=?",(intended,uid))
            n+=1
    db.commit();return n
def seed(db):
    for name,intent in [("Uncodemy_Historical_Blog_URL_Inventory.csv","historical_review"),("Uncodemy_Alternative_Blog_Routes.csv","historical_review"),("Uncodemy_Course_Page_Performance.csv","review")]:
        import_csv(db,ROOT/"seeds"/name,intent)

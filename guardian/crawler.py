import hashlib, ipaddress, socket, time, re, urllib.robotparser, gzip
from urllib.parse import urlsplit, urljoin
from lxml import html, etree
import httpx
from .urls import normalize, family, discoverable
from .config import SITE_ROOT, env, number
from .db import now
UA="UncodemySEOGuardian/1.0"
MAX_BYTES=4*1024*1024
class FetchError(Exception): pass
class Crawler:
    def __init__(self, transport=None, safety_check=True):
        self.client=httpx.Client(timeout=httpx.Timeout(20,connect=8),follow_redirects=False,headers={"User-Agent":UA},trust_env=False,transport=transport)
        self.last=0; self.robots={}; self.delay=max(0.25,float(env("CRAWL_DELAY_SECONDS","1"))); self.safety_check=safety_check
    def close(self): self.client.close()
    def check_host(self,u):
        if not normalize(u): raise FetchError("URL outside allowed host or invalid")
        if self.safety_check:
            for info in socket.getaddrinfo(urlsplit(u).hostname,None):
                if not ipaddress.ip_address(info[4][0]).is_global: raise FetchError("Private/nonpublic address refused")
    def request(self,u):
        self.check_host(u)
        time.sleep(max(0,self.delay-(time.monotonic()-self.last)));self.last=time.monotonic()
        with self.client.stream("GET",u) as r:
            if r.status_code in (429,503):
                retry=r.headers.get("retry-after","")
                self.last=time.monotonic()+min(60,int(retry)) if retry.isdigit() else time.monotonic()+5
            b=bytearray()
            for c in r.iter_bytes(chunk_size=32768):
                b.extend(c)
                if len(b)>MAX_BYTES: raise FetchError("Response exceeded body cap")
            return r.status_code,dict(r.headers),bytes(b)
    def robots_for(self,u):
        p=urlsplit(u); origin=f"{p.scheme}://{p.netloc}"
        if origin not in self.robots:
            rp=urllib.robotparser.RobotFileParser()
            try:
                status,_,raw=self.fetch(origin+"/robots.txt",respect=False)
                if status==200: rp.parse(raw.decode("utf-8","replace").splitlines())
                elif status in (404,410): rp.parse(["User-agent: *","Allow: /"])
                else: rp.parse(["User-agent: *","Disallow: /"])
            except Exception: rp.parse(["User-agent: *","Disallow: /"])
            d=rp.crawl_delay(UA) or rp.crawl_delay("*")
            if d: self.delay=max(self.delay,d)
            self.robots[origin]=rp
        return self.robots[origin]
    def fetch(self,u,respect=True,with_final=False):
        visited=set()
        for _ in range(8):
            if u in visited: raise FetchError("Redirect loop")
            visited.add(u); self.check_host(u)
            if respect and not self.robots_for(u).can_fetch(UA,u): raise FetchError("Blocked by robots.txt")
            status,h,b=self.request(u)
            if status in (301,302,303,307,308) and h.get("location"):
                target=normalize(h["location"],u)
                if not target: return (status,h,b,u) if with_final else (status,h,b)
                u=target; continue
            return (status,h,b,u) if with_final else (status,h,b)
        raise FetchError("Redirect limit exceeded")
    def discover_sitemaps(self,db):
        root=SITE_ROOT; rp=self.robots_for(root)
        queue=list(rp.site_maps() or [])+[urljoin(root,"/sitemap.xml")];visited=set(); found=set(); complete=True
        maxurls=number("MAX_DISCOVERY_URLS",100000)
        while queue and len(found)<maxurls and len(visited)<1000:
            u=normalize(queue.pop(0))
            if not u or u in visited: continue
            visited.add(u)
            try:
                status,_,body=self.fetch(u)
                if status in (404,410): continue
                if status!=200: complete=False;continue
                if body.startswith(b"\x1f\x8b"):
                    import io
                    with gzip.GzipFile(fileobj=io.BytesIO(body)) as z: body=z.read(MAX_BYTES+1)
                    if len(body)>MAX_BYTES: raise FetchError("Sitemap inflated beyond cap")
                doc=etree.fromstring(body,parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,huge_tree=False))
                tag=etree.QName(doc).localname
                for loc in doc.xpath("//*[local-name()='loc']/text()"):
                    x=normalize(loc)
                    if not x:continue
                    if tag=="sitemapindex": queue.append(x)
                    elif tag=="urlset": found.add(x)
                    else: complete=False
                    if len(found)>=maxurls:break
            except Exception: complete=False
        if queue or len(found)>=maxurls: complete=False
        if complete and found: db.write("UPDATE urls SET in_sitemap=0")
        for u in sorted(found): db.inventory(u,"sitemap",family(u),sitemap=True)
        db.inventory(root,"root",family(root));db.commit()
        return len(found),complete
def simhash(text):
    words=re.findall(r"\w+",text.lower()); v=[0]*64
    for i in range(max(0,len(words)-2)):
        h=int.from_bytes(hashlib.blake2b(" ".join(words[i:i+3]).encode(),digest_size=8).digest(),"big")
        for j in range(64):v[j]+=1 if h>>j&1 else -1
    return f"{sum((1<<j) for j,x in enumerate(v) if x>0):016x}"
def parse(u,status,h,body,final):
    r=dict(http_status=status,final_url=final,title="",canonical="",robots=h.get("x-robots-tag",""),word_count=0,content_hash=None,simhash=None,h1_count=0,internal_links=0,removed=0,content_sample="",indexable=0,error=None)
    links=[]
    if not body or ("html" not in h.get("content-type","").lower() and b"<html" not in body[:2000].lower()): return r,links
    doc=html.fromstring(body)
    r["title"]=" ".join(doc.xpath("//title/text()"))[:500]
    can=doc.xpath("//link[contains(concat(' ',translate(@rel,'CANONICAL','canonical'),' '),' canonical ')]/@href")
    r["canonical"]=urljoin(final,can[0])[:3000] if can else ""
    meta=doc.xpath("//meta[translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='robots' or translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='googlebot']/@content")
    r["robots"]=(", ".join([r["robots"]]+meta))[:2000]
    r["h1_count"]=len(doc.xpath("//h1"))
    for href in doc.xpath("//a/@href"):
        x=normalize(href,final)
        if x and discoverable(x):links.append(x)
    links=list(dict.fromkeys(links))
    r["internal_links"]=len(links)
    for e in doc.xpath("//script|//style|//nav|//footer|//header|//noscript|//aside"):
        e.drop_tree()
    main=doc.xpath("//main|//article")
    txt=" ".join((main[0] if main else doc).text_content().split())
    norm=" ".join(re.findall(r"\w+",txt.lower()))
    r["word_count"]=len(norm.split());r["content_sample"]=txt[:3000]
    r["content_hash"]=hashlib.sha256(norm.encode()).hexdigest() if norm else None
    r["simhash"]=simhash(norm) if r["word_count"]>=100 else None
    r["removed"]=int(bool(re.search(r"article removed|this article has been removed|page (?:not found|has been removed)|^410\b",r["title"]+" "+txt[:500],re.I)))
    r["indexable"]=int(status==200 and "noindex" not in r["robots"].lower())
    return r,links
def scan(c,u):
    t=time.monotonic()
    try:
        status,h,b,final=c.fetch(u,with_final=True)
        r,links=parse(u,status,h,b,final)
    except Exception as e:
        r=dict(http_status=None,final_url=u,title="",canonical="",robots="",word_count=0,content_hash=None,simhash=None,h1_count=0,internal_links=0,removed=0,content_sample="",indexable=0,error=str(e)[:800]);links=[]
    r["elapsed_ms"]=int((time.monotonic()-t)*1000)
    return r,links

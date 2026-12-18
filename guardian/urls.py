from urllib.parse import urlsplit, urlunsplit, urljoin
from .config import HOSTS
import re
def normalize(raw, base=None):
    if not raw: return None
    try:
        u=urlsplit(urljoin(base or "",raw.strip()))
        if u.scheme.lower() not in ("http","https") or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,80,443): return None
        if len(raw)>3000 or any(ord(x)<32 for x in raw): return None
        path=u.path or "/"
        # Keep exact path case, slash, scheme and queries for historical identity.
        return urlunsplit((u.scheme.lower(),u.netloc.lower(),path,u.query,""))
    except (ValueError,TypeError): return None
def family(url):
    p=urlsplit(url).path.lower()
    if p.startswith("/hi/blogs/") or p.startswith("/blogs/"): return "alternative_blog"
    if p.startswith("/blog/") or p=="/blog": return "blog"
    if p.startswith("/course/") or "training-course" in p: return "course"
    if p.startswith("/tool/"): return "tool"
    if p.startswith("/learn/"): return "interview"
    if p.startswith("/tutorial/"): return "tutorial"
    return "other"
def discoverable(url):
    u=urlsplit(url)
    return not u.query and not re.search(r'\.(?:pdf|jpg|jpeg|png|webp|gif|svg|css|js|zip|mp4|woff2?|ico)$',u.path,re.I) and not re.search(r'/(?:admin|login|logout|checkout|api|cart)(?:/|$)',u.path,re.I)

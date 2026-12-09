import re, time, threading, urllib.parse, urllib.request, xml.etree.ElementTree as ET
NS={"a":"http://www.w3.org/2005/Atom"}
_last=0.0
_lock=threading.Lock()
_cache={}
def parse_feed(data):
    rows=[]
    root=ET.fromstring(data)
    if root.tag != "{http://www.w3.org/2005/Atom}feed": raise ValueError("arXiv 返回的不是 Atom feed")
    for e in root.findall("a:entry",NS):
        m=re.search(r"/abs/(.+?)(?:v(\d+))?$",e.findtext("a:id",default="",namespaces=NS))
        if not m: continue
        ident,version=m.groups(); version=int(version or 1)
        rows.append(dict(arxiv_id=ident,version=version,title=" ".join(e.findtext("a:title",default="",namespaces=NS).split()),authors=", ".join(x.findtext("a:name",default="",namespaces=NS) for x in e.findall("a:author",NS)),summary=" ".join(e.findtext("a:summary",default="",namespaces=NS).split()),published=e.findtext("a:published",default="",namespaces=NS),updated=e.findtext("a:updated",default="",namespaces=NS),categories=", ".join(x.get("term","") for x in e.findall("a:category",NS)),url=f"https://arxiv.org/abs/{ident}v{version}",pdf_url=f"https://arxiv.org/pdf/{ident}v{version}",doi=e.findtext("{http://arxiv.org/schemas/atom}doi",default="")))
    return rows
def fetch(query,limit=30,retries=2,timeout=20,*,start=0,latest=True):
    # A single Streamlit server serializes all requests; cache avoids repeated requests.
    with _lock:
        key=(query.strip(),limit,start,latest)
        cached=_cache.get(key)
        if cached and time.monotonic()-cached[0]<300: return [dict(row) for row in cached[1]]
        rows=_fetch(query,limit,retries,timeout,start=start,latest=latest)
        _cache[key]=(time.monotonic(),rows)
        return [dict(row) for row in rows]

def _fetch(query,limit=30,retries=2,timeout=20,*,start=0,latest=True):
    global _last
    if not query.strip(): raise ValueError("请输入关键词")
    params = {"search_query": "all:" + query.strip(), "start": start,
              "max_results": min(max(int(limit),1),100),
              "sortBy": "submittedDate" if latest else "relevance", "sortOrder": "descending"}
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(params)
    for attempt in range(retries+1):
        delay=3-(time.monotonic()-_last)
        if delay>0: time.sleep(delay)
        _last=time.monotonic()
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"AI4Robot/0.2 personal research"})
            with urllib.request.urlopen(req,timeout=timeout) as response: return parse_feed(response.read(5000000))
        except (OSError,ET.ParseError,ValueError) as e:
            if attempt==retries: raise RuntimeError(f"arXiv 请求失败: {e}") from e

"""Read Zotero from a fixed loopback endpoint on explicit user action."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, ProxyHandler, build_opener
from urllib.error import HTTPError
from services.reading import NoRedirect

BASE = "http://127.0.0.1:23119/api/users/0/"
MAX_RESPONSE = 5_000_000

def urlopen(request, timeout):
    return build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=timeout)

def _items(route, timeout, server_id=""):
    from services.cloud_runtime import is_public
    if is_public():
        raise RuntimeError("在线服务不能直连访客电脑的 Zotero，请使用 Connector 或 RIS")
    request = Request(BASE+route,headers={"Accept":"application/json","User-Agent":"AI4Robot/1.0"})
    if server_id:
        request.add_header("Zotero-Server-ID",server_id)
    try:
        with urlopen(request,timeout=timeout) as response:
            items = json.loads(response.read(MAX_RESPONSE+1))
            server = getattr(response,"headers",{}).get("Zotero-Server-ID","")
    except HTTPError as error:
        raise RuntimeError(f"Zotero 本地 API 返回 HTTP {error.code}，请检查本机设置或重新查询文献") from None
    except (OSError,ValueError):
        raise RuntimeError("无法连接 Zotero，请启动 Zotero 并启用本机 API") from None
    if not isinstance(items,list):
        raise RuntimeError("Zotero 返回格式异常")
    return [(item.get("data") or {},item.get("key") or (item.get("data") or {}).get("key",""))
            for item in items if isinstance(item,dict)], server

def valid_key(key):
    return isinstance(key,str) and bool(re.fullmatch(r"[A-Za-z0-9]{1,32}",key))

def search(query, limit=20, timeout=4):
    if not query.strip():
        raise ValueError("请输入 Zotero 搜索词")
    items,server = _items("items/top?"+urlencode({"q":query.strip(),"limit":min(max(int(limit),1),50)}),timeout)
    result = []
    for data,key in items:
        if not valid_key(key) or data.get("itemType") in ("attachment","note","annotation"):
            continue
        names = [x.get("name") or " ".join(filter(None,(x.get("firstName"),x.get("lastName"))))
                 for x in data.get("creators",[])]
        result.append(dict(key=key,title=data.get("title") or "无标题",authors=", ".join(names),
                           doi=data.get("DOI") or "",date=data.get("date") or "",server=server,
                           url="zotero://select/library/items/"+key))
    return result

class NoteText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

def annotations(key, timeout=4, server_id=""):
    if not valid_key(key):
        raise ValueError("无效的 Zotero 条目 ID")
    items,_ = _items(f"items/{key}/children?limit=50",timeout,server_id)
    rows = []
    attachments = []
    for doc,child_key in items:
        if doc.get("itemType") == "note":
            content = NoteText()
            content.feed((doc.get("note") or "")[:10000])
            rows.append(dict(kind="Zotero 笔记",page="",text=" ".join(content.parts).strip()))
        if doc.get("contentType") == "application/pdf" and valid_key(child_key):
            attachments.append(child_key)
    for attachment in attachments[:3]:
        children,_ = _items(f"items/{attachment}/children?limit=50",timeout,server_id)
        for doc,_ in children:
            if doc.get("itemType") == "annotation":
                rows.append(dict(kind="Zotero 批注",page=doc.get("annotationPageLabel") or "",
                                 text=" · ".join(filter(None,[doc.get("annotationText"),doc.get("annotationComment")]))[:5000]))
    return rows

def ris(paper):
    def clean(text):
        return " ".join(str(text or "").split())
    lines = ["TY  - JOUR", "TI  - "+clean(paper.get("title"))]
    lines.extend("AU  - "+clean(author) for author in (paper.get("authors") or "").split(", ") if author)
    if paper.get("published"):
        lines.append("PY  - "+clean(paper["published"])[:4])
    if paper.get("url"):
        lines.append("UR  - "+clean(paper["url"]))
    if paper.get("summary"):
        lines.append("AB  - "+clean(paper["summary"]))
    if not paper["arxiv_id"].startswith(("openalex:", "crossref:")):
        lines[0] = "TY  - UNPB"
        lines.append("N1  - arXiv:"+clean(paper["arxiv_id"]))
    if paper.get("venue"):
        lines.append("JO  - "+clean(paper["venue"]))
    doi = clean(paper.get("doi"))
    if doi:
        lines.append("DO  - "+doi)
    return "\r\n".join(lines+["ER  - ",""])

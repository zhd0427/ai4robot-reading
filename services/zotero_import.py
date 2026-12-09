"""User-triggered import into the same-machine Zotero personal library."""
from dataclasses import dataclass
from hashlib import md5
import json
import os
import time
import re
import secrets
from threading import Lock
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request

from services import paper_code, paper_service, zotero_local, zotero_pdf

ROOT = "http://127.0.0.1:23119/api/"
PERSONAL = "users/0/items"
LOCK = Lock()
KEY_ALPHABET = "23456789ABCDEFGHIJKLMNPQRSTUVWXYZ"

class ImportErrorLocal(RuntimeError):
    pass

@dataclass(frozen=True)
class ImportResult:
    key: str
    existed: bool
    pdf_saved: bool
    pdf_problem: str = ""

@dataclass(frozen=True)
class Collection:
    key: str | None
    name: str
    path: str
    server: str

def _object_key(value):
    return isinstance(value,str) and bool(re.fullmatch(r"[23456789ABCDEFGHIJKLMNPQRSTUVWXYZ]{8}",value))

def _request(route, *, server="", key="", payload=None, timeout=5, write_token="", library_version="", precondition="", binary=None, form=None, expect_json=True):
    from services.cloud_runtime import is_public
    if is_public():
        raise ImportErrorLocal("在线服务不能写入访客电脑的 Zotero，请使用 Connector 或 RIS")
    headers = {"Accept":"application/json","User-Agent":"AI4Robot/1.0"}
    if server:
        headers["Zotero-Server-ID"] = server
    if key:
        headers["Zotero-API-Key"] = key
    if library_version:
        headers["If-Unmodified-Since-Version"] = library_version
    elif write_token:
        headers["Zotero-Write-Token"] = write_token
    if precondition:
        headers["If-None-Match"] = precondition
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    elif form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(form).encode("utf-8")
    elif binary is not None:
        headers["Content-Type"] = "application/octet-stream"
        body = binary
    request = Request(ROOT+route,data=body,headers=headers)
    with zotero_local.urlopen(request,timeout=timeout) as response:
        raw = response.read(zotero_local.MAX_RESPONSE+1)
        remote_id = response.headers.get("Zotero-Server-ID","")
        version = response.headers.get("Last-Modified-Version","")
        if len(raw) > zotero_local.MAX_RESPONSE:
            raise ImportErrorLocal("Zotero 返回的数据过多")
        data = json.loads(raw) if expect_json and route and raw else None
        return data,remote_id,version

def _public_link(value):
    try:
        url = urlsplit(value or "")
        if (url.scheme in ("http","https") and url.hostname and not url.username and not url.password
                and not any(c.isspace() for c in value)):
            return value
    except ValueError:
        pass
    return ""

def _title(value):
    return " ".join(unicodedata.normalize("NFKC",value or "").casefold().split())

def _arxiv(paper):
    return next((identity for value in (paper.get("arxiv_id"),paper.get("url"),paper.get("pdf_url"),paper.get("doi"))
                 if (identity := paper_code.arxiv_id(value))),"")

def _first_author(item):
    for creator in item.get("creators") or []:
        if creator.get("creatorType") != "author":
            continue
        fullname = creator.get("name") or " ".join(filter(None,(creator.get("firstName"),creator.get("lastName"))))
        return _title(fullname)
    return ""

def _doi(item):
    return paper_service.normalize_doi(item.get("DOI") or item.get("doi") or item.get("url"))

def _match(item, paper, arxiv, doi):
    if item.get("itemType") in ("attachment","note","annotation") or item.get("deleted"):
        return False
    item_doi = _doi(item)
    item_arxiv = next((identity for field in ("archiveID","url","DOI")
                      if (identity := paper_code.arxiv_id(item.get(field)))),"")
    if not item_arxiv:
        extra = re.search(r"(?im)^\s*arxiv\s*:\s*([^\s]+)",item.get("extra") or "")
        item_arxiv = paper_code.arxiv_id(extra[1]) if extra else ""
    if arxiv and item_arxiv:
        return arxiv == item_arxiv
    if not arxiv and doi and item_doi:
        return doi == item_doi
    if arxiv and item_doi:
        return False
    expected = "preprint" if arxiv else "journalArticle"
    author = _title((paper.get("authors") or "").split(", ",1)[0])
    return (item.get("itemType") == expected and _title(item.get("title")) == _title(paper["title"])
            and bool(author) and author == _first_author(item))

def _existing_item(paper, server, arxiv, doi):
    # In a large library exact identifiers may be indexed differently from titles.
    candidate_keys = {}
    library_version = ""
    queries = dict.fromkeys((paper["title"],arxiv,doi))
    for query in filter(None,queries):
        params = urlencode({"q":query,"qmode":"everything" if query!=paper["title"] else "titleCreatorYear",
                            "limit":100})
        docs,_,seen_version = _request(PERSONAL+"/top?"+params,server=server)
        if not isinstance(docs,list):
            raise ImportErrorLocal("无法读取 Zotero 查重结果")
        if library_version and seen_version and library_version != seen_version:
            raise ImportErrorLocal("Zotero 文献库在查重期间有变动，请重新点击导入")
        library_version = seen_version or library_version
        for row in docs:
            if isinstance(row,dict):
                item = row.get("data") or {}
                key = row.get("key") or item.get("key")
                if zotero_local.valid_key(key) and _match(item,paper,arxiv,doi):
                    candidate_keys[key] = None
    if len(candidate_keys)>1:
        raise ImportErrorLocal("Zotero 中有多个匹配条目，请在 Zotero 文献库手动选择关联")
    return next(iter(candidate_keys),None),library_version

def _payload(paper, arxiv, doi, collection):
    title = paper["title"].strip()
    item = {
        "itemType":"preprint" if arxiv else "journalArticle",
        "title":title,
        "creators":[{"creatorType":"author","name":author.strip()}
                    for author in (paper.get("authors") or "").split(", ") if author.strip()],
        "abstractNote":paper.get("summary") or "",
        "date":(paper.get("published") or "")[:10],
        "url":_public_link(paper.get("url")),
    }
    if arxiv:
        item.update(repository="arXiv",archiveID=arxiv)
    if doi:
        item["DOI"] = doi
    if collection:
        item["collections"] = [collection]
    return item

def _server_id():
    _,server,_ = _request("")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",server):
        raise ImportErrorLocal("一键导入需要 Zotero 10 或更新版本，可先下载 RIS 导入")
    return server

def collections():
    try:
        server = _server_id()
        rows,_,_ = _request("users/0/collections",server=server)
        if not isinstance(rows,list):
            raise ImportErrorLocal("无法读取 Zotero 分类目录")
    except (OSError,ValueError) as error:
        raise _friendly_error(error) from None
    entries = {}
    for row in rows:
        data = row.get("data",{})
        key = data.get("key") or row.get("key")
        if _object_key(key) and data.get("name") and not data.get("deleted"):
            entries[key] = (data["name"],data.get("parentCollection"))
    targets = [Collection(None,"仅我的文库","我的文库（不加入分类）",server)]
    for key,(name,parent) in entries.items():
        parts = [name]
        visited = {key}
        while parent in entries and parent not in visited:
            visited.add(parent)
            parent_name,parent = entries[parent]
            parts.append(parent_name)
        targets.append(Collection(key,name,"我的文库 / "+" / ".join(reversed(parts)),server))
    return [targets[0],*sorted(targets[1:],key=lambda item:(item.path.casefold(),item.key))]

def collection_uri(target,item_key=None):
    if target.key and _object_key(target.key):
        return "zotero://select/library/collections/"+target.key
    if target.key is None and _object_key(item_key):
        return "zotero://select/library/items/"+item_key
    return ""

def open_collection(target,item_key):
    from services.cloud_runtime import is_public
    if is_public():
        return False
    uri = collection_uri(target,item_key)
    if not uri or not hasattr(os,"startfile"):
        return False
    try:
        os.startfile(uri)
        return True
    except OSError:
        return False

def _check_destination(target,server):
    if target.server != server:
        raise ImportErrorLocal("Zotero 文献库已切换，请重新读取分类并确认")
    if target.key is None:
        return
    if not _object_key(target.key):
        raise ImportErrorLocal("无效 Zotero 分类")
    try:
        row,_,_ = _request("users/0/collections/"+target.key,server=server)
    except HTTPError as error:
        if error.code == 404:
            raise ImportErrorLocal("所选 Zotero 分类已不存在，请刷新分类后重新选择") from None
        raise
    data = row.get("data",{}) if isinstance(row,dict) else {}
    if data.get("name")!=target.name or data.get("deleted"):
        raise ImportErrorLocal("所选 Zotero 分类已更改，请刷新分类后重新选择")

def _random_key():
    return "".join(secrets.choice(KEY_ALPHABET) for _ in range(8))

def _stored_pdf(existing,server,pdf_url):
    """Return (already stored, empty attachment to resume)."""
    rows,_,_ = _request(f"{PERSONAL}/{existing}/children?limit=100",server=server)
    if not isinstance(rows,list):
        raise ImportErrorLocal("无法核对 Zotero 中的已有附件")
    resume = None
    for row in rows:
        data = row.get("data",{})
        key = data.get("key") or row.get("key")
        if not (_object_key(key) and data.get("linkMode") in ("imported_url","imported_file")
                and data.get("contentType") == "application/pdf"):
            continue
        try:
            _request(f"{PERSONAL}/{key}/file",server=server,expect_json=False)
        except HTTPError as error:
            # NoRedirect exposes the official local file redirect without reading the file.
            if error.code in (302,303,307) and error.headers and error.headers.get("Location","").startswith("file://"):
                return True,None
            if error.code != 404:
                raise
        if data.get("title") == "PDF 原文" and data.get("url","") == pdf_url:
            resume = key
    return False,resume

def _authorize(server, cache):
    auth,_,_ = _request("local/authorize",server=server,payload={"appName":"AI4Robot"},timeout=120)
    key = auth.get("key") if isinstance(auth,dict) else None
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9]{32}",key):
        raise ImportErrorLocal("Zotero 未返回有效写入授权")
    if auth.get("remember") is True:
        cache[server] = key
    return key

def _authorized_request(route,server,cache,**options):
    remembered = cache.get(server)
    key = remembered or _authorize(server,cache)
    try:
        return _request(route,server=server,key=key,**options)
    except HTTPError as error:
        if error.code != 401 or not remembered:
            raise
        cache.pop(server,None)
        return _request(route,server=server,key=_authorize(server,cache),**options)

def _upload_file(attachment,pdf,filename,server,cache):
    route = f"{PERSONAL}/{attachment}/file"
    registered,_,_ = _authorized_request(route,server,cache,precondition="*",form={
        "md5":md5(pdf,usedforsecurity=False).hexdigest(),"filename":filename,
        "filesize":len(pdf),"mtime":int(time.time()*1000),"contentType":"application/pdf",
    })
    if isinstance(registered,dict) and registered.get("exists")==1:
        return
    token = registered.get("uploadKey","") if isinstance(registered,dict) else ""
    if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9]{32}",token):
        raise ImportErrorLocal("Zotero 没有返回可用的 PDF 上传许可")
    # Use only the fixed loopback address, never a URL provided by a response.
    _request("local/uploads/"+token,binary=pdf,timeout=20,expect_json=False)
    _authorized_request(route,server,cache,precondition="*",form={"upload":token},expect_json=False)

def _result_key(success,index):
    values = success.get(str(index),{}) if isinstance(success,dict) else {}
    return (values.get("key") or (values.get("data") or {}).get("key")) if isinstance(values,dict) else None

def _import(paper,target,cache,local_pdf):
    server = _server_id()
    _check_destination(target,server)
    arxiv = _arxiv(paper)
    doi = "10.48550/arxiv."+arxiv if arxiv else _doi(paper)
    existing,library_version = _existing_item(paper,server,arxiv,doi)
    pdf_url = _public_link(paper.get("pdf_url"))
    objects = []
    if existing:
        parent_key = existing
        if target.key:
            parent,_,_ = _request(f"{PERSONAL}/{parent_key}",server=server)
            data = parent.get("data") if isinstance(parent,dict) else None
            if not isinstance(data,dict):
                raise ImportErrorLocal("无法核对已有 Zotero 条目的分类")
            old = data.get("collections") or []
            if target.key not in old:
                objects.append({"key":parent_key,"version":data.get("version",parent.get("version")),
                                "collections":[*old,target.key]})
        pdf_saved,resume = _stored_pdf(existing,server,pdf_url)
    else:
        parent_key = _random_key()
        objects.append(dict(_payload(paper,arxiv,doi,target.key),key=parent_key))
        pdf_saved,resume = False,None

    content = None
    pdf_problem = ""
    child_index = None
    if not pdf_saved:
        try:
            content = zotero_pdf.download(pdf_url) if local_pdf is None else local_pdf
        except zotero_pdf.PDFUnavailable as error:
            pdf_problem = str(error)
        if content and not resume:
            child_index = len(objects)
            attachment = {"itemType":"attachment","parentItem":parent_key,
                          "linkMode":"imported_file" if local_pdf is not None else "imported_url",
                          "title":"PDF 原文","contentType":"application/pdf"}
            if pdf_url:
                attachment["url"] = pdf_url
            objects.append(attachment)

    if objects:
        result,_,_ = _authorized_request(PERSONAL,server,cache,payload=objects,library_version=library_version)
        if not isinstance(result,dict) or not isinstance(result.get("successful"),dict):
            raise ImportErrorLocal("Zotero 没有确认写入，请先检查选定分类")
        successful = result["successful"]
        if objects[0].get("itemType") != "attachment":
            unchanged = result.get("unchanged",{})
            saved = _result_key(successful,0) or (unchanged.get("0") if isinstance(unchanged,dict) else "")
            if saved != parent_key:
                raise ImportErrorLocal("Zotero 未确认文献已放入所选分类")
        if child_index is not None:
            resume = _result_key(successful,child_index)

    if content:
        if not _object_key(resume):
            pdf_problem = "Zotero 已保存文献，但没有创建 PDF 附件"
        else:
            label = re.sub(r"[^A-Za-z0-9._-]","-",arxiv or paper["arxiv_id"])[:70]
            try:
                _upload_file(resume,content,f"paper-{label}.pdf",server,cache)
                pdf_saved = True
            except (OSError,ValueError,ImportErrorLocal) as error:
                pdf_problem = str(_friendly_error(error))
    return ImportResult(parent_key,bool(existing),pdf_saved,pdf_problem)

def _friendly_error(error):
    if isinstance(error,ImportErrorLocal):
        return error
    if isinstance(error,HTTPError):
        messages = {
            401:"Zotero 写入授权已失效，请重新点击导入",
            403:"Zotero 未授权。请确认本机 API 已启用，并在 Zotero 弹窗点「允许」",
            404:"当前 Zotero 未找到目标或不支持此接口",
            409:"Zotero 正在处理其他更改，请稍后再试",
            412:"Zotero 库或条目已变动，请核对后重试",
            429:"Zotero 授权操作过于频繁，请稍后再试",
        }
        return ImportErrorLocal(messages.get(error.code,f"Zotero 返回 HTTP {error.code}"))
    if isinstance(error,TimeoutError):
        return ImportErrorLocal("等待 Zotero 超时。请检查 Zotero 弹窗和文献库")
    if isinstance(error,OSError):
        return ImportErrorLocal("无法连接本机 Zotero。请打开 Zotero，并启用「设置 → 高级」中的本机 API")
    return ImportErrorLocal("Zotero 返回了无法识别的数据")

def import_paper(paper, target, authorization_cache=None, *, local_pdf=None):
    if not (paper.get("title") or "").strip():
        raise ValueError("论文缺少标题，无法导入")
    if not isinstance(target,Collection):
        raise ImportErrorLocal("请先明确选择 Zotero 分类")
    if local_pdf is not None:
        zotero_pdf.validate(local_pdf)
    if not LOCK.acquire(blocking=False):
        raise ImportErrorLocal("另一篇论文正在等待 Zotero 导入，请稍后再试")
    try:
        return _import(paper,target,authorization_cache if authorization_cache is not None else {},local_pdf)
    except (OSError,ValueError,ImportErrorLocal) as error:
        raise _friendly_error(error) from None
    finally:
        LOCK.release()

"""Search OpenAlex; no local data or credentials are sent except the query."""
import json
import os
import urllib.parse
import urllib.request
import urllib.error

def parse_results(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ValueError("OpenAlex 返回格式无效")
    rows=[]
    for item in payload["results"]:
        ident=(item.get("id") or "").removeprefix("https://openalex.org/")
        if not ident.startswith("W") or not ident[1:].isdigit(): continue
        inv=item.get("abstract_inverted_index") or {}
        positions={}
        for word, indexes in inv.items():
            for index in indexes:
                if isinstance(index,int) and 0 <= index < 100000: positions[index]=word
        summary=" ".join(positions[k] for k in sorted(positions))
        authors=", ".join((a.get("author") or {}).get("display_name", "") for a in item.get("authorships",[]))
        location=item.get("best_oa_location") or {}
        doi=item.get("doi") or ""
        published=item.get("publication_date") or ""
        source = (item.get("primary_location") or {}).get("source") or {}
        item_type = item.get("type")
        work_type = ""
        if item_type == "article" and source.get("type") == "journal":
            work_type = "journal-article"
        elif item_type == "preprint":
            work_type = "preprint"
        elif item_type == "proceedings-article" or source.get("type") == "conference":
            work_type = "conference-paper"
        rows.append(dict(
            arxiv_id="openalex:"+ident, version=1, title=item.get("display_name") or "无标题",
            authors=authors, summary=summary, published=published+"T00:00:00Z" if published else "",
            updated=item.get("updated_date") or "", categories="OpenAlex · "+(item_type or "类型未知"),
            url=doi or item.get("id"), pdf_url=location.get("pdf_url") or "", doi=doi,
            venue=source.get("display_name") or "", work_type=work_type,
        ))
    return rows

def fetch(query,limit=30,timeout=20,*,page=1,journal_only=False,latest=False):
    if not query.strip(): raise ValueError("请输入关键词")
    params={"search":query.strip(),"per_page":min(max(int(limit),1),100)}
    if page > 1:
        params["page"] = page
    if journal_only:
        params["filter"] = "type:article,primary_location.source.type:journal"
    if latest:
        params["sort"] = "publication_date:desc"
    key=os.environ.get("OPENALEX_API_KEY", "").strip()
    if key: params["api_key"]=key
    req=urllib.request.Request("https://api.openalex.org/works?"+urllib.parse.urlencode(params),headers={"User-Agent":"AI4Robot/0.2"})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            rows = parse_results(json.loads(response.read(10000000)))
            return [row for row in rows if row["work_type"] == "journal-article"] if journal_only else rows
    except urllib.error.HTTPError as exc:
        if exc.code in (401,403,429): raise RuntimeError(f"OpenAlex 请求受限（HTTP {exc.code}）；请检查免费额度或 API 密钥。") from None
        raise RuntimeError(f"OpenAlex 请求失败（HTTP {exc.code}）") from None
    except (OSError,ValueError) as exc:
        raise RuntimeError("OpenAlex 请求失败或响应无效；请检查网络。") from None

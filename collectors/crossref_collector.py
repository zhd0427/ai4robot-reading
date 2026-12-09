"""Browse allowlisted journals by ISSN using Crossref's public metadata API."""
from datetime import date
from html import unescape
import json
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from services.paper_service import normalize_doi


JOURNALS = {
    "RA-L": ("IEEE Robotics and Automation Letters", "2377-3766",
             "https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=7083369"),
    "T-RO": ("IEEE Transactions on Robotics", "1941-0468",
             "https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=8860"),
    "IJRR": ("The International Journal of Robotics Research", "1741-3176",
             "https://journals.sagepub.com/home/ijr"),
}
WORK_FIELDS = "DOI,title,author,abstract,published,published-online,published-print,issued,type"


def publication_date(item):
    for field in ("published", "published-online", "published-print", "issued"):
        parts = (item.get(field) or {}).get("date-parts") or []
        if not parts or not parts[0]:
            continue
        try:
            year, *rest = parts[0]
            if len(rest) == 2:
                return date(year, *rest).isoformat() + "T00:00:00Z"
            if len(rest) == 1 and 1 <= rest[0] <= 12:
                return f"{year:04d}-{rest[0]:02d}"
            if not rest and 1 <= year <= 9999:
                return f"{year:04d}"
        except (TypeError, ValueError):
            continue
    return ""


def parse_results(payload, journal):
    message = payload.get("message") if isinstance(payload, dict) else None
    items = message.get("items") if isinstance(message, dict) else None
    if not isinstance(items, list):
        raise ValueError("Crossref 返回格式无效")
    rows = []
    for item in items:
        if not isinstance(item, dict) or item.get("type") != "journal-article":
            continue
        doi = normalize_doi(item.get("DOI"))
        title = next(iter(item.get("title") or []), "").strip()
        if not doi or not title:
            continue
        authors = [author.get("name") or " ".join(filter(None, (author.get("given"), author.get("family"))))
                   for author in item.get("author") or []]
        summary = " ".join(unescape(re.sub(r"<[^>]*>", " ", item.get("abstract") or "")).split())
        rows.append(dict(
            arxiv_id="crossref:" + doi, version=1, title=title, authors=", ".join(filter(None, authors)),
            summary=summary, published=publication_date(item), updated="", categories="Crossref",
            url="https://doi.org/" + quote(doi, safe="/"), pdf_url="", doi=doi,
            venue=JOURNALS[journal][0], work_type="journal-article",
        ))
    return rows


def fetch(journal, query="", limit=30, timeout=20, *, start=0):
    if journal not in JOURNALS:
        raise ValueError("请选择支持的期刊")
    _, issn, _ = JOURNALS[journal]
    params = {"filter": "type:journal-article", "sort": "published", "order": "desc",
              "rows": min(max(int(limit), 1), 100), "offset": start, "select": WORK_FIELDS}
    if query.strip():
        params["query.bibliographic"] = query.strip()
    request = Request(f"https://api.crossref.org/journals/{issn}/works?{urlencode(params)}",
                      headers={"User-Agent": "AI4Robot/0.2 (research workbench)", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return parse_results(json.loads(response.read(5_000_000)), journal)
    except HTTPError as exc:
        raise RuntimeError(f"Crossref 请求失败（HTTP {exc.code}）") from None
    except (OSError, ValueError) as exc:
        if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
            raise RuntimeError("Crossref 等待响应超时，请稍后再试。") from None
        raise RuntimeError("Crossref 请求失败或响应无效，请稍后再试。") from None

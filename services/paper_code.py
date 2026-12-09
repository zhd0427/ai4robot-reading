"""Find explicit paper/repository references without making network requests."""
import re
from urllib.parse import urlsplit

from services.paper_service import normalize_doi

ARXIV = re.compile(r"(?:[0-9]{4}\.[0-9]{4,5}|[a-z][a-z.-]*/[0-9]{7})(?:v[0-9]+)?", re.IGNORECASE)
GITHUB = re.compile(r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)", re.IGNORECASE)

def arxiv_id(value):
    value = (value or "").strip()
    doi = normalize_doi(value)
    if doi.startswith("10.48550/arxiv."):
        value = doi.removeprefix("10.48550/arxiv.")
    if value.lower().startswith("arxiv:"):
        value = value[6:].strip()
    try:
        url = urlsplit(value)
    except ValueError:
        return ""
    if url.hostname in ("arxiv.org", "www.arxiv.org", "export.arxiv.org"):
        prefix, _, ident = url.path.lstrip("/").partition("/")
        if prefix in ("abs","pdf","html"):
            value = ident.removesuffix(".pdf").rstrip("/")
    if ARXIV.fullmatch(value):
        return re.sub(r"v\d+$", "", value.lower())
    return ""

def _matches(paper, citation):
    cited_arxiv = arxiv_id(citation)
    cited_doi = normalize_doi(citation)
    versions = {arxiv_id(paper.get(field)) for field in ("arxiv_id","url","pdf_url","doi")}
    identifiers = {normalize_doi(paper.get(field)) for field in ("doi","url")}
    return bool((cited_arxiv and cited_arxiv in versions) or (cited_doi and cited_doi in identifiers))

def papers_in_readme(repo, papers):
    return [p for p in papers if any(_matches(p, reference) for reference in repo.get("paper_urls",()))]

def code_routes(paper, repos):
    """Treat links as leads. A mention does not establish authorship or reproducibility."""
    routes = {}
    stored = {repo["name"].casefold():repo for repo in repos}
    for owner,name in GITHUB.findall(paper.get("summary") or ""):
        name = name.rstrip(".").removesuffix(".git")
        if not name or owner.lower() in ("topics","orgs","users","marketplace","collections"):
            continue
        label = owner + "/" + name
        routes[label.casefold()] = (stored.get(label.casefold()) or {
            "name": label, "url": "https://github.com/"+label,
        }, "论文摘要提及")
    for repo in repos:
        if papers_in_readme(repo,(paper,)):
            routes[repo["name"].casefold()] = (repo,"仓库 README 引用了论文")
    return list(routes.values())

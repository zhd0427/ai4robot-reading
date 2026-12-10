import sqlite3
import re
from urllib.parse import unquote
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone
import db
from services import schema_v4

LATEST_VERSION = 6
def migrate(path=None):
    path = Path(path) if path is not None else db.database_path()
    db.init_db(path)
    with closing(sqlite3.connect(path, timeout=15)) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > LATEST_VERSION:
            raise RuntimeError("数据库版本高于支持版本")
        while version < LATEST_VERSION:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                version = conn.execute("PRAGMA user_version").fetchone()[0]
                if version > LATEST_VERSION:
                    raise RuntimeError("数据库版本高于支持版本")
                if version == LATEST_VERSION:
                    break
                next_version = version + 1
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
                backup = path.with_name(f"{path.name}.before-v{next_version}-{stamp}.bak")
                with closing(sqlite3.connect(path)) as source, closing(sqlite3.connect(backup)) as target:
                    source.backup(target)
                _upgrade(conn, next_version)
                conn.execute(f"PRAGMA user_version={next_version}")
                version = next_version
    return path

def _upgrade(conn, version):
    if version == 1:
        conn.execute("""CREATE TABLE IF NOT EXISTS papers (arxiv_id TEXT PRIMARY KEY,
            version INTEGER NOT NULL,title TEXT NOT NULL,authors TEXT,summary TEXT,published TEXT,
            updated TEXT,categories TEXT,url TEXT,pdf_url TEXT,favorite INTEGER NOT NULL DEFAULT 0,
            reading_status TEXT NOT NULL DEFAULT '待读',notes TEXT NOT NULL DEFAULT '')""")
    elif version == 2:
        conn.execute("""CREATE TABLE IF NOT EXISTS paper_identifiers (
            paper_id TEXT NOT NULL, kind TEXT NOT NULL, value TEXT NOT NULL, evidence TEXT NOT NULL,
            PRIMARY KEY(paper_id,kind,value), FOREIGN KEY(paper_id) REFERENCES papers(arxiv_id))""")
        for ident, url in conn.execute("SELECT arxiv_id,url FROM papers WHERE arxiv_id LIKE 'openalex:%'"):
            if doi := normalize_doi(url):
                conn.execute("INSERT OR IGNORE INTO paper_identifiers VALUES (?, 'doi', ?, ?)", (ident,doi,url))
    elif version == 3:
        conn.execute("""CREATE TABLE IF NOT EXISTS research_records (id INTEGER PRIMARY KEY,
            kind TEXT NOT NULL,title TEXT NOT NULL,paper_id TEXT,content TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    elif version == 4:
        schema_v4.upgrade(conn)
    elif version == 5:
        conn.execute("""CREATE TABLE IF NOT EXISTS content_summaries (
            kind TEXT NOT NULL, item_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
            text TEXT NOT NULL, origin TEXT NOT NULL,
            updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(kind,item_id))""")
    elif version == 6:
        conn.execute("""CREATE TABLE IF NOT EXISTS explicitly_saved_papers (
            paper_id TEXT PRIMARY KEY REFERENCES papers(arxiv_id),
            saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS explicitly_saved_repos (
            repo_id TEXT PRIMARY KEY REFERENCES repositories(id),
            saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS daily_news_refresh (
            day TEXT PRIMARY KEY, status TEXT NOT NULL)""")

def normalize_doi(value):
    value=unquote((value or '').strip()).lower()
    value=re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)', '',value)
    return value if re.fullmatch(r'10\.\d{4,9}/[^\s<>]+',value) else ''

def source_name(paper_id):
    if paper_id.startswith("openalex:"):
        return "OpenAlex"
    if paper_id.startswith("crossref:"):
        return "Crossref"
    return "arXiv"

def save_papers(rows,path=None,*,explicit=False):
    with closing(sqlite3.connect(migrate(path),timeout=10)) as c, c:
        for row in rows:
            previous=c.execute("SELECT version FROM papers WHERE arxiv_id=?",(row["arxiv_id"],)).fetchone()
            c.execute("INSERT INTO papers (arxiv_id,version,title,authors,summary,published,updated,categories,url,pdf_url) VALUES (:arxiv_id,:version,:title,:authors,:summary,:published,:updated,:categories,:url,:pdf_url) ON CONFLICT(arxiv_id) DO UPDATE SET version=excluded.version,title=excluded.title,authors=excluded.authors,summary=excluded.summary,published=excluded.published,updated=excluded.updated,categories=excluded.categories,url=excluded.url,pdf_url=excluded.pdf_url WHERE excluded.version>=papers.version",row)
            if previous is not None and row["version"] < previous[0]:
                continue
            ident = row["arxiv_id"]
            if explicit:
                c.execute("INSERT OR IGNORE INTO explicitly_saved_papers(paper_id) VALUES (?)", (ident,))
            fields = {"doi": normalize_doi(row.get("doi")), "venue": row.get("venue"),
                      "work_type": row.get("work_type")}
            for kind, value in fields.items():
                if not value:
                    continue
                evidence = row["doi"] if kind == "doi" else source_name(ident)
                c.execute("DELETE FROM paper_identifiers WHERE paper_id=? AND kind=?", (ident, kind))
                c.execute("INSERT INTO paper_identifiers VALUES (?, ?, ?, ?)", (ident, kind, value, evidence))
def list_papers(path=None):
    with closing(sqlite3.connect(migrate(path))) as c:
        c.row_factory=sqlite3.Row
        papers = {row["arxiv_id"]: dict(row) for row in c.execute("SELECT * FROM papers ORDER BY published DESC")}
        for ident, kind, value in c.execute("SELECT paper_id,kind,value FROM paper_identifiers WHERE kind IN ('venue','work_type')"):
            if ident in papers:
                papers[ident][kind] = value
        return list(papers.values())

def list_explicit_papers(path=None):
    papers = list_papers(path)
    with closing(sqlite3.connect(migrate(path))) as c:
        ids = {row[0] for row in c.execute("SELECT paper_id FROM explicitly_saved_papers")}
    return [paper for paper in papers if paper["arxiv_id"] in ids]
def update_state(ident,favorite,status,notes,path=None):
    if status not in ("待读","阅读中","已读"): raise ValueError("无效状态")
    with closing(sqlite3.connect(migrate(path),timeout=10)) as c, c:
        c.execute("UPDATE papers SET favorite=?,reading_status=?,notes=? WHERE arxiv_id=?",(int(bool(favorite)),status,notes,ident))


def directions(row):
    import json
    config = Path(__file__).resolve().parent.parent / "config" / "paper_keywords.json"
    terms = json.loads(config.read_text(encoding="utf-8"))
    content = (row.get("title", "") + " " + row.get("summary", "")).casefold()
    return [name for name, words in terms.items() if any(w.casefold() in content for w in words)]

def filter_papers(rows, keyword="", days=None, direction="全部", favorites=False, now=None):
    from datetime import timedelta
    now = now or datetime.now(timezone.utc)
    selected=[]
    for row in rows:
        if keyword.casefold() not in " ".join(row.get(k, "") or "" for k in ("title", "summary", "authors")).casefold(): continue
        if favorites and not row["favorite"]: continue
        if direction != "全部" and direction not in directions(row): continue
        if days is not None:
            try:
                date=datetime.fromisoformat(row["published"].replace("Z", "+00:00"))
                if date.tzinfo is None: continue
                if date < now-timedelta(days=days) or date > now: continue
            except (ValueError, TypeError): continue
        selected.append(row)
    return selected


def related_papers(path=None):
    """Find cross-source matches by exact DOI; preserve all source records."""
    with closing(sqlite3.connect(migrate(path))) as c:
        c.row_factory=sqlite3.Row
        rows=c.execute("""SELECT a.paper_id AS left_id, b.paper_id AS right_id, a.value AS doi, p.title AS right_title, p.url AS right_url
        FROM paper_identifiers a JOIN paper_identifiers b ON a.kind=b.kind AND a.value=b.value AND a.paper_id<>b.paper_id
        JOIN papers p ON p.arxiv_id=b.paper_id
        WHERE a.kind='doi' ORDER BY b.paper_id""").fetchall()
        result={}
        for row in rows:
            if source_name(row["left_id"]) != source_name(row["right_id"]):
                result.setdefault(row["left_id"], []).append(dict(row))
        return result


def doi_by_paper(path=None):
    """Return indexed DOI values for saved papers."""
    with closing(sqlite3.connect(migrate(path))) as conn:
        return dict(conn.execute("SELECT paper_id,value FROM paper_identifiers WHERE kind='doi'"))

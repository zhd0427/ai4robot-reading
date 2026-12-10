"""Store radar records and per-source run history."""
from contextlib import contextmanager, closing
import json
import sqlite3
from services.paper_service import migrate

@contextmanager
def connect(path=None):
    with closing(sqlite3.connect(migrate(path), timeout=15)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            yield conn

def save_news(rows, path=None):
    with connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        for item in rows:
            previous = conn.execute("SELECT url FROM news_ids WHERE source=? AND external_id=?",
                                    (item["source"], item["external_id"])).fetchone()
            row = dict(item, url=previous[0]) if previous else item
            conn.execute("""INSERT INTO news_items(url,source,title,summary,published,category,provenance)
                VALUES(:url,:source,:title,:summary,:published,:category,:provenance)
                ON CONFLICT(url) DO UPDATE SET title=excluded.title, summary=excluded.summary,
                published=COALESCE(NULLIF(excluded.published,''),news_items.published),
                category=excluded.category WHERE excluded.source=news_items.source""", row)
            conn.execute("INSERT OR IGNORE INTO news_ids VALUES(:source,:external_id,:url)", row)

def news(path=None):
    with connect(path) as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM news_items ORDER BY published DESC, collected DESC")]

def favorite_news(url, state, path=None):
    with connect(path) as conn:
        conn.execute("UPDATE news_items SET favorite=? WHERE url=?", (int(state), url))

def save_repos(rows, path=None, *, explicit=False):
    with connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        for row in rows:
            stored = conn.execute("SELECT details FROM repositories WHERE id=?", (row["id"],)).fetchone()
            details = dict(json.loads(stored[0]) if stored else {}, **row)
            conn.execute("""INSERT INTO repositories(id,details) VALUES(?,?)
                ON CONFLICT(id) DO UPDATE SET details=excluded.details""",
                         (row["id"],json.dumps(details,ensure_ascii=False)))
            if explicit:
                conn.execute("INSERT OR IGNORE INTO explicitly_saved_repos(repo_id) VALUES (?)", (row["id"],))

def repos(path=None):
    with connect(path) as conn:
        return [dict(json.loads(r["details"]), favorite=r["favorite"], collected=r["collected"])
                for r in conn.execute("SELECT * FROM repositories ORDER BY favorite DESC, collected DESC")]

def explicit_repos(path=None):
    with connect(path) as conn:
        return [dict(json.loads(r["details"]), favorite=r["favorite"], collected=r["collected"])
                for r in conn.execute("""SELECT r.* FROM repositories r
                    JOIN explicitly_saved_repos s ON s.repo_id=r.id
                    ORDER BY r.favorite DESC, s.saved_at DESC""")]

def favorite_repo(ident, state, path=None):
    with connect(path) as conn:
        conn.execute("UPDATE repositories SET favorite=? WHERE id=?", (int(state), ident))

def log(source, status, count, detail="", path=None):
    with connect(path) as conn:
        conn.execute("INSERT INTO collection_runs(source,status,count,detail) VALUES(?,?,?,?)",
                     (source,status,count,detail[:250]))

def runs(path=None):
    with connect(path) as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM collection_runs ORDER BY id DESC LIMIT 100")]

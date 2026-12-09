import sqlite3

def upgrade(conn):
    for sql in (
        """CREATE TABLE IF NOT EXISTS news_items(url TEXT PRIMARY KEY, source TEXT NOT NULL,
           title TEXT NOT NULL, summary TEXT, published TEXT, category TEXT, provenance TEXT,
           collected TEXT DEFAULT CURRENT_TIMESTAMP, favorite INTEGER NOT NULL DEFAULT 0)""",
        """CREATE TABLE IF NOT EXISTS news_ids(source TEXT, external_id TEXT, url TEXT REFERENCES news_items(url),
           PRIMARY KEY(source,external_id))""",
        """CREATE TABLE IF NOT EXISTS repositories(id TEXT PRIMARY KEY, details TEXT NOT NULL,
           collected TEXT DEFAULT CURRENT_TIMESTAMP, favorite INTEGER NOT NULL DEFAULT 0)""",
        """CREATE TABLE IF NOT EXISTS collection_runs(id INTEGER PRIMARY KEY, source TEXT, status TEXT,
           count INTEGER, detail TEXT, finished TEXT DEFAULT CURRENT_TIMESTAMP)""",
        """CREATE TABLE IF NOT EXISTS workflow_lock(id INTEGER PRIMARY KEY CHECK(id=1), owner TEXT, expires REAL)""",
        """CREATE TABLE IF NOT EXISTS record_details(id INTEGER PRIMARY KEY
           REFERENCES research_records(id) ON DELETE CASCADE, payload TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS zotero_links(paper_id TEXT PRIMARY KEY REFERENCES papers(arxiv_id),
           item_key TEXT NOT NULL)""",
    ):
        conn.execute(sql)
    try:
        conn.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS record_search USING fts5(
            title, content, content='research_records', content_rowid='id', tokenize='trigram')""")
    except sqlite3.OperationalError as error:
        if not any(word in str(error).lower() for word in ('no such module','no such tokenizer','error in tokenizer')):
            raise
        return
    conn.execute("INSERT INTO record_search(record_search) VALUES('rebuild')")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS research_search_insert AFTER INSERT ON research_records BEGIN
        INSERT INTO record_search(rowid,title,content) VALUES(new.id,new.title,new.content); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS research_search_delete AFTER DELETE ON research_records BEGIN
        INSERT INTO record_search(record_search,rowid,title,content) VALUES('delete',old.id,old.title,old.content); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS research_search_update AFTER UPDATE ON research_records BEGIN
        INSERT INTO record_search(record_search,rowid,title,content) VALUES('delete',old.id,old.title,old.content);
        INSERT INTO record_search(rowid,title,content) VALUES(new.id,new.title,new.content); END""")

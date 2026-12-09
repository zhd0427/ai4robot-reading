import tempfile, unittest, sqlite3
from pathlib import Path
from contextlib import closing
from collectors.arxiv_collector import parse_feed
from collectors.openalex_collector import parse_results
from services.paper_service import save_papers, list_papers, update_state, related_papers, normalize_doi

FEED=b'''<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom"><entry><id>http://arxiv.org/abs/2301.11111v3</id><title>Test paper</title><summary>Text</summary><arxiv:doi>10.1234/Example</arxiv:doi></entry></feed>'''
class LinkingTests(unittest.TestCase):
    def test_exact_identifier_link_preserves_both(self):
        arxiv=parse_feed(FEED)[0]
        openalex=parse_results({'results':[{'id':'https://openalex.org/W123','display_name':'Published version','doi':'https://doi.org/10.1234/example'}]})[0]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'x.db'; save_papers([arxiv,openalex],path)
            update_state(arxiv['arxiv_id'],True,'阅读中','A',path)
            update_state(openalex['arxiv_id'],False,'已读','B',path)
            rel=related_papers(path); self.assertEqual(rel[arxiv['arxiv_id']][0]['right_id'],'openalex:W123')
            self.assertEqual({r['notes'] for r in list_papers(path)},{'A','B'})
            self.assertEqual(len(list_papers(path)),2)
            self.assertTrue(list(Path(d).glob('*.before-v2-*.bak')))
    def test_no_title_only_match(self):
        self.assertEqual(normalize_doi('https://doi.org/10.1234/EXAMPLE'),'10.1234/example')
        self.assertEqual(normalize_doi('not a doi'),'')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.db'; row=parse_feed(FEED)[0]; row['doi']=''; other=dict(row,arxiv_id='openalex:W999')
            save_papers([row,other],p); self.assertEqual(related_papers(p),{})
    def test_v1_migration_preserves_state(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.db'
            with closing(sqlite3.connect(p)) as c, c:
                c.execute("CREATE TABLE resources(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, url TEXT, summary TEXT, status TEXT, created_at TEXT)")
                c.execute("CREATE TABLE papers(arxiv_id TEXT PRIMARY KEY,version INTEGER NOT NULL,title TEXT NOT NULL,authors TEXT,summary TEXT,published TEXT,updated TEXT,categories TEXT,url TEXT,pdf_url TEXT,favorite INTEGER NOT NULL DEFAULT 0,reading_status TEXT NOT NULL DEFAULT '待读',notes TEXT NOT NULL DEFAULT '')")
                c.execute("INSERT INTO papers(arxiv_id,version,title,url,notes) VALUES ('openalex:W5',1,'Original','https://doi.org/10.1234/xx','Keep')")
                c.execute('PRAGMA user_version=1')
            self.assertEqual(list_papers(p)[0]['notes'],'Keep')
            with closing(sqlite3.connect(next(Path(d).glob('*.before-v2-*.bak')))) as b:
                self.assertEqual(b.execute('PRAGMA user_version').fetchone()[0],1)
                self.assertEqual(b.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertEqual(b.execute('SELECT notes FROM papers').fetchone()[0],'Keep')

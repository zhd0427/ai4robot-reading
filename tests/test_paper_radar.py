import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from collectors.arxiv_collector import parse_feed,fetch
from services.paper_service import save_papers,list_papers,update_state
FEED=b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>https://arxiv.org/abs/2501.12345v2</id><title>Robot test</title><summary>Example</summary><published>2025-01-01T00:00:00Z</published><updated>2025-01-02T00:00:00Z</updated><author><name>A</name></author><category term="cs.RO"/></entry></feed>'''
class PaperTests(unittest.TestCase):
    def test_parse_persistence(self):
        rows=parse_feed(FEED); self.assertEqual((rows[0]['arxiv_id'],rows[0]['version']),('2501.12345',2))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'research.db'; save_papers(rows,path); update_state('2501.12345',True,'已读','中文笔记',path); save_papers(rows,path)
            saved=list_papers(path); self.assertEqual(len(saved),1); self.assertEqual((saved[0]['favorite'],saved[0]['notes']),(1,'中文笔记')); self.assertTrue(list(Path(d).glob('*.bak')))
    def test_offline(self):
        with patch('collectors.arxiv_collector.urllib.request.urlopen',side_effect=OSError('offline')), patch('collectors.arxiv_collector.time.sleep'):
            with self.assertRaises(RuntimeError): fetch('robot',retries=1)

    def test_filters(self):
        from services.paper_service import filter_papers
        from datetime import datetime,timezone
        rows=[dict(title="Robot grasping", summary="imitation learning", authors="A", published="2026-12-07T00:00:00Z", favorite=1),dict(title="Other",summary="",authors="B",published="2026-10-01T00:00:00Z",favorite=0)]
        now=datetime(2026,12,8,tzinfo=timezone.utc)
        self.assertEqual(len(filter_papers(rows,"grasp",7,"IL",True,now)),1)
        self.assertEqual(len(filter_papers(rows,"grasp",7,"RL",True,now)),0)
        self.assertEqual(len(filter_papers(rows,"",1,"全部",False,now)),1)
    def test_error_document_rejected(self):
        with self.assertRaises(ValueError): parse_feed(b"<html></html>")
    def test_upgrade_and_older_version(self):
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"test.db"
            with closing(sqlite3.connect(path)) as c, c:
                c.execute("CREATE TABLE resources (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, url TEXT, summary TEXT, status TEXT, created_at TEXT)")
                c.execute("INSERT INTO resources(kind,title) VALUES ('paper','Existing')")
            rows=parse_feed(FEED); save_papers(rows,path); update_state(rows[0]['arxiv_id'],True,'阅读中','保留',path)
            old=dict(rows[0],version=1,title='Older'); save_papers([old],path)
            self.assertEqual(list_papers(path)[0]['title'],'Robot test')
            self.assertEqual(list_papers(path)[0]['notes'],'保留')
            with closing(sqlite3.connect(next(Path(d).glob('*.bak')))) as c:
                self.assertEqual(c.execute('SELECT title FROM resources').fetchone()[0],'Existing')
                self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')


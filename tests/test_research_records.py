import tempfile,unittest
from pathlib import Path
from services import research_records as r
class RecordsTests(unittest.TestCase):
    def test_crud(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'db.sqlite'; i=r.create('understanding','论文理解','问题：测试','2401.00001',p)
            self.assertEqual(len(r.list_records('understanding','测试',p)),1)
            r.update(i,'修改','个人想法','2401.00001',p); row=r.list_records(path=p)[0]
            self.assertIn('个人想法',r.markdown(row)); self.assertEqual(row['paper_id'],'2401.00001')
            r.delete(i,p); self.assertEqual(r.list_records(path=p),[])
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): r.create('bad','x','',path=Path(d)/'x.db')

    def test_graph_uses_user_content(self):
        graph=r.understanding_graph('## 研究问题\n抓取草莓\n## 我的理解和想法\n需要验证')
        self.assertIn('抓取草莓',graph); self.assertIn('需要验证',graph); self.assertIn('待填写',graph)

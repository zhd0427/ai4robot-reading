import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from services import paper_analysis, paper_code, paper_service, radar_store, record_metadata, research_records, zotero_pdf

PAPER_ID = "2501.12345"
PAPER = dict(arxiv_id=PAPER_ID, version=2, title="Fruit picking with visual control",
             authors="Example", summary="Source at https://github.com/lab/fruitbot.",
             published="2025-01-09T00:00:00Z", updated="", categories="cs.RO",
             url=f"https://arxiv.org/abs/{PAPER_ID}v2", pdf_url="")
REPO = dict(id="42", name="lab/fruitbot", url="https://github.com/lab/fruitbot",
            paper_urls=[f"https://arxiv.org/pdf/{PAPER_ID}v1.pdf"], license="MIT")

class PaperJourneyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        scope = patch.dict(os.environ,{"AI4ROBOT_DATA_ROOT":temp.name})
        scope.start()
        self.addCleanup(scope.stop)
        paper_service.save_papers([PAPER], explicit=True)

    def paper_page(self):
        app = AppTest.from_file("app.py",default_timeout=12).run()
        app.sidebar.radio[0].set_value("文献阅读").run()
        self.assertFalse(app.exception)
        return app

    def test_explicit_references_only(self):
        unrelated = dict(REPO,name="lab/guess",url="https://github.com/lab/guess",paper_urls=["https://arxiv.org/abs/2501.12346"])
        routes = paper_code.code_routes(PAPER,[REPO,unrelated])
        self.assertEqual([(repo["name"],label) for repo,label in routes],[("lab/fruitbot","仓库 README 引用了论文")])
        self.assertEqual(paper_code.papers_in_readme(unrelated,[PAPER]),[])
        published = dict(PAPER,arxiv_id="openalex:W123",url="https://doi.org/10.4321/work")
        self.assertEqual(paper_code.papers_in_readme(dict(REPO,paper_urls=["https://doi.org/10.4321/WORK"]),[published]),[published])

    def test_analysis_requires_explicit_send(self):
        with patch.dict(os.environ,{"AI4ROBOT_LLM_ENABLED":"1",
                                   "AI4ROBOT_LLM_URL":"http://127.0.0.1:12345/chat",
                                   "AI4ROBOT_LLM_MODEL":"test"}):
            response = '{"problem":"识别果实（摘要）","method":"视觉引导（摘要）","evaluation":"当前资料未说明"}'
            with patch("services.reading.summarize",return_value=response) as model:
                app = self.paper_page()
                app.button(key="paper-ai-"+PAPER_ID).click().run()
                self.assertFalse(app.exception)
                model.assert_not_called()
                app.button(key="analysis-run-"+PAPER_ID).click().run()
                self.assertFalse(app.exception)
                model.assert_called_once()
                self.assertTrue(model.call_args.kwargs["consent"])
                self.assertIn("视觉引导（摘要）",[item.value for item in app.text])
                self.assertEqual(app.session_state["paper-brief-result-"+PAPER_ID][0]["evaluation"],"当前资料未说明")
                self.assertEqual(app.button(key="zot-import-"+PAPER_ID).label,"导入 Zotero 精读")

    def test_unconfigured_analysis_offers_prompt(self):
        with patch.dict(os.environ,{"AI4ROBOT_LLM_ENABLED":"0"}):
            app = self.paper_page()
            app.button(key="paper-ai-"+PAPER_ID).click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("尚未启用" in item.value for item in app.info))
            self.assertTrue(any(PAPER["summary"] in item.value for item in app.code))

    def test_public_pdf_failure_uses_abstract(self):
        with patch("services.zotero_pdf.download",side_effect=zotero_pdf.PDFUnavailable("test")), patch(
            "services.reading.summarize",return_value='{"problem":"问题","method":"方法","evaluation":"未知"}'
        ) as model:
            _, pages, notice = paper_analysis.generate(PAPER,include_pdf=True)
        self.assertEqual(pages,[])
        self.assertIn("使用已有标题和摘要",notice)
        self.assertIn(PAPER["summary"],model.call_args.args[0])

    def test_configure_api_and_test_without_sending_paper(self):
        with patch.dict(os.environ,{"AI4ROBOT_LLM_ENABLED":"0"}), patch(
            "services.reading.summarize",return_value="OK"
        ) as model:
            app = self.paper_page()
            app.button(key="paper-ai-"+PAPER_ID).click().run()
            fields = {item.label:item for item in app.text_input}
            fields["完整 API 地址"].set_value("https://example.com/v1/chat/completions")
            fields["模型 ID"].set_value("test-model")
            fields["API Key（本地免鉴权可留空）"].set_value("test-key")
            app.button(key="FormSubmitter:analysis-api-config-"+PAPER_ID+"-保存并启用").click().run()
            self.assertFalse(app.exception)
            model.assert_not_called()
            app.button(key="analysis-test-api-"+PAPER_ID).click().run()
            model.assert_called_once()
            self.assertEqual(model.call_args.args,("请回复 OK。",))
            self.assertEqual(model.call_args.kwargs["config"].key,"test-key")
            self.assertTrue(any("连接成功" in message.value for message in app.success))
            app.button(key="analysis-clear-config-"+PAPER_ID).click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("尚未启用" in message.value for message in app.info))

    def test_write_understanding_and_return(self):
        app = self.paper_page()
        app.button(key="paper-understand-"+PAPER_ID).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.sidebar.radio[0].value,"我的理解")
        self.assertEqual(app.selectbox(key="new-paper-understanding-"+PAPER_ID).value,PAPER_ID)
        app.button(key="FormSubmitter:new-understanding-新建记录").click().run()
        self.assertFalse(app.exception)
        note = research_records.list_records("understanding")[0]
        self.assertEqual(note["paper_id"],PAPER_ID)
        app.button(key="record-back-paper").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.sidebar.radio[0].value,"文献阅读")
        self.assertIsNotNone(app.button(key=f"paper-note-{PAPER_ID}-{note['id']}"))

    def test_retired_pdf_menu_selection_returns_to_paper_radar(self):
        app = AppTest.from_file("app.py")
        app.session_state["workbench_page"] = "PDF 精读"
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.sidebar.radio[0].value, "文献阅读")
        self.assertEqual(len(app.sidebar.radio[0].options), 10)
        self.assertNotIn("本地 PDF 精读", app.sidebar.radio[0].options)
        self.assertEqual(app.button(key="zot-import-"+PAPER_ID).label, "导入 Zotero 精读")

    def test_reproduction_saves_code_and_paper(self):
        radar_store.save_repos([REPO])
        app = self.paper_page()
        app.button(key=f"paper-reproduce-{PAPER_ID}-{REPO['name']}").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.sidebar.radio[0].value,"项目复现")
        self.assertEqual(app.selectbox(key="new-paper-reproduction-"+PAPER_ID).value,PAPER_ID)
        self.assertTrue(any(x.label=="仓库 URL" and x.value==REPO["url"] for x in app.text_input))
        app.button(key="FormSubmitter:new-reproduction-新建记录").click().run()
        self.assertFalse(app.exception)
        task = research_records.list_records("reproduction")[0]
        self.assertEqual(task["paper_id"],PAPER_ID)
        self.assertEqual(record_metadata.load(task["id"])["repo"],REPO["url"])

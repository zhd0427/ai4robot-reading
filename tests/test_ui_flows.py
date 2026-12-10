import os
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services import radar_store, research_records

class UIFiles(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        scope = patch.dict(os.environ,{"AI4ROBOT_DATA_ROOT":directory.name})
        scope.start()
        self.addCleanup(scope.stop)

    def open_page(self, page):
        app = AppTest.from_file("app.py").run()
        app.sidebar.radio[0].set_value(page).run()
        self.assertFalse(app.exception)
        return app

    def test_news_and_repo_favorites_and_candidate(self):
        radar_store.save_news([dict(url="https://example.org/post",source="ieee",title="Example",
            summary="demo",published="2026-12-08T00:00:00Z",category="other",provenance="fixture",external_id="x")])
        radar_store.save_repos([dict(id="1",name="demo/robot",description="manual",
            language="Python",stars=1,updated="",license="MIT",url="https://github.com/demo/robot")], explicit=True)
        app = self.open_page("产业新闻")
        app.button(key="news-fav-https://example.org/post").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(radar_store.news()[0]["favorite"],1)
        app = self.open_page("GitHub 项目")
        app.button(key="repo-fav-1").click().run()
        app.button(key="candidate-1").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(radar_store.repos()[0]["favorite"],1)
        self.assertEqual(research_records.list_records("reproduction")[0]["title"],"demo/robot")

    def test_note_form_saves_persistent_record(self):
        app = self.open_page("科研知识库")
        app.text_input[0].set_value("新笔记")
        app.button(key="FormSubmitter:new-note-新建记录").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(research_records.list_records("note")[0]["title"],"新笔记")

    def test_search_requires_explicit_reproduction(self):
        repo = dict(id="42",name="demo/search",description="robot",language="Python",
                    stars=5,updated="",license="MIT",url="https://github.com/demo/search")
        app = self.open_page("GitHub 项目")
        with patch("collectors.github_collector.fetch", return_value=[repo]):
            next(b for b in app.button if b.label == "搜索 GitHub").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(radar_store.repos(), [])
        self.assertEqual(radar_store.explicit_repos(), [])
        app.button(key="save-repo-42").click().run()
        self.assertFalse(app.exception)
        self.assertEqual([r["id"] for r in radar_store.explicit_repos()], ["42"])

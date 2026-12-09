import contextvars
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import db
from services import reading, research_records, workspace_transfer, zotero_local, zotero_import
from nodes import ssh_probe


class CloudTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        token = db.set_workspace_root()
        self.addCleanup(db.reset_workspace_root, token)
        self.addCleanup(reading.set_session_model, None)

    def test_context_isolation_and_fail_closed(self):
        with patch.dict(os.environ, {"AI4ROBOT_RUNTIME": "public"}):
            with self.assertRaises(RuntimeError):
                db.data_root()
            first, second = contextvars.Context(), contextvars.Context()
            first.run(db.set_workspace_root, self.root / "a")
            second.run(db.set_workspace_root, self.root / "b")
            first.run(research_records.create, "note", "甲", "私有笔记")
            self.assertEqual(second.run(research_records.list_records), [])
            self.assertEqual(first.run(research_records.list_records)[0]["title"], "甲")

    def test_json_roundtrip_and_no_overwrite(self):
        source, target = self.root / "a.db", self.root / "b.db"
        research_records.create("note", "中文理解", "页码 2", path=source,
                                details={"source": "https://arxiv.org/abs/2406.09246"})
        raw = workspace_transfer.export_data(source)
        workspace_transfer.import_data(raw, target)
        self.assertEqual(json.loads(raw)["tables"],
                         json.loads(workspace_transfer.export_data(target))["tables"])
        self.assertEqual(research_records.list_records(query="中文", path=target)[0]["title"], "中文理解")
        with self.assertRaises(ValueError):
            workspace_transfer.import_data(raw, target)

    def test_invalid_restore_rolls_back(self):
        source, target = self.root / "a.db", self.root / "b.db"
        research_records.create("note", "有效记录", "", path=source)
        doc = json.loads(workspace_transfer.export_data(source))
        doc["tables"]["content_summaries"] = [{"unknown": "bad"}]
        with self.assertRaises(ValueError):
            workspace_transfer.import_data(json.dumps(doc).encode(), target)
        self.assertEqual(research_records.list_records(path=target), [])
        for raw in (b"{}", b"not JSON", b"x" * (workspace_transfer.MAX_BYTES + 1)):
            with self.assertRaises(ValueError):
                workspace_transfer.import_data(raw, target)

    def test_public_model_never_uses_server_key_or_private_endpoint(self):
        with patch.dict(os.environ, {"AI4ROBOT_RUNTIME": "public", "AI4ROBOT_LLM_ENABLED": "1",
                                    "AI4ROBOT_LLM_URL": "https://api.deepseek.com/chat/completions",
                                    "AI4ROBOT_LLM_MODEL": "test", "AI4ROBOT_LLM_KEY": "server-secret"}):
            reading.set_session_model(None)
            self.assertIsNone(reading.endpoint())
            with patch("services.reading.build_opener") as opener:
                with self.assertRaises(ValueError):
                    reading.summarize("private", consent=True)
                opener.assert_not_called()
            for url in ("http://localhost:8000/v1", "https://127.0.0.1/v1",
                        "https://example.org/v1", "https://api.deepseek.com:8443/v1"):
                self.assertIsNone(reading.endpoint(reading.ModelConfig(url, "test")))
            self.assertIsNotNone(reading.endpoint(reading.ModelConfig(
                "https://api.deepseek.com/chat/completions", "test", "visitor-key")))

    def test_public_hardware_and_zotero_have_no_side_effects(self):
        with patch.dict(os.environ, {"AI4ROBOT_RUNTIME": "public", "AI4ROBOT_SSH_ENABLED": "1",
                                    "AI4ROBOT_SSH_HOST": "user@host"}):
            runner = Mock()
            self.assertIn("未连接", ssh_probe.probe(runner)["status"])
            runner.assert_not_called()
            with patch("services.zotero_local.urlopen") as network:
                with self.assertRaises(RuntimeError):
                    zotero_local.search("robot")
                with self.assertRaises(RuntimeError):
                    zotero_import._request("items")
                self.assertFalse(zotero_import.open_collection(None, ""))
                network.assert_not_called()

    def test_cloud_all_pages_and_two_visitors(self):
        from streamlit.testing.v1 import AppTest
        pages = ("科研首页", "文献阅读", "我的理解", "GitHub 项目", "项目复现",
                 "实验管理", "产业新闻", "科研知识库", "科研日报周报", "计算节点管理")
        with patch.dict(os.environ, {"AI4ROBOT_PUBLIC_DATA_ROOT": str(self.root)}):
            app = AppTest.from_file("cloud_app.py").run()
            self.assertEqual(len(app.sidebar.radio[0].options), len(pages))
            self.assertNotIn("本地 PDF 精读", app.sidebar.radio[0].options)
            for page in pages:
                app.sidebar.radio[0].set_value(page).run()
                self.assertFalse(app.exception, page)
            first = app.session_state["_public_workspace"]
            app.sidebar.radio[0].set_value("科研知识库").run()
            app.text_input[0].set_value("访客甲的理解")
            app.button(key="FormSubmitter:new-note-新建记录").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(research_records.list_records(
                path=self.root / first / "database/research.db")[0]["title"], "访客甲的理解")
            other = AppTest.from_file("cloud_app.py").run()
            self.assertFalse(other.exception)
            second = other.session_state["_public_workspace"]
            self.assertNotEqual(first, second)
            self.assertEqual(research_records.list_records(
                path=self.root / second / "database/research.db"), [])
        os.environ.pop("AI4ROBOT_RUNTIME", None)


if __name__ == "__main__":
    unittest.main()

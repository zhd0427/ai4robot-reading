import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services import content_summaries as summaries

class ContentSummaryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"test.db"

    def test_shared_identifier_does_not_mix_sources_and_changes_discard_stale_text(self):
        item = summaries.source("paper",dict(arxiv_id="1",title="Robot navigation",summary="A navigation method"))
        repo = summaries.source("repository",dict(id="1",name="lab/navigation",description="Robot navigation"))
        summaries.save([(item,"这项方法针对机器人导航。"),(repo,"这个仓库提供导航工具。")],path=self.path)
        self.assertEqual(summaries.load([item],self.path)["1"][0],"这项方法针对机器人导航。")
        self.assertEqual(summaries.load([repo],self.path)["1"][0],"这个仓库提供导航工具。")
        updated = summaries.source("paper",dict(arxiv_id="1",title="Robot navigation",summary="A different method"))
        self.assertEqual(summaries.load([updated],self.path),{})

    def test_missing_abstract_scope_and_chinese_news(self):
        paper = summaries.source("paper",dict(arxiv_id="2",title="Survey of imitation learning for robotic manipulation"))
        self.assertEqual(paper.basis,"仅论文标题")
        self.assertIn("模仿学习",summaries.baseline(paper))
        self.assertIn("未提供摘要",summaries.baseline(paper))
        news = summaries.source("news",dict(url="https://example.org/post",title="Humanoids",
            summary="团队发布用于工厂巡检的人形机器人。更多细节见原文。"))
        self.assertEqual(summaries.baseline(news),"团队发布用于工厂巡检的人形机器人。")

    def test_model_uses_public_metadata_and_only_saves_complete_chinese_batch(self):
        item = summaries.source("paper",dict(arxiv_id="3",title="Robot navigation",
            summary="A navigation method",notes="PRIVATE COMMENT"))
        with patch("services.content_summaries.reading.summarize",
                   return_value='[{"id":"0","summary":"研究提出一种机器人导航方法。"}]') as ai, patch(
                   "services.content_summaries.save") as save:
            summaries.generate([item])
            request = ai.call_args.args[0]
            self.assertNotIn("PRIVATE COMMENT",request)
            self.assertIn("A navigation method",request)
            self.assertEqual(save.call_args.args[0][0][1],"研究提出一种机器人导航方法。")
        with patch("services.content_summaries.reading.summarize",return_value='[]'), patch(
                 "services.content_summaries.save") as save:
            with self.assertRaises(RuntimeError):
                summaries.generate([item])
            save.assert_not_called()

import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from services import robot_paper_topics as topics


CONTROL = {
    "arxiv_id": "2501.98765", "version": 1, "title": "Impedance control for a robot arm",
    "summary": "The robot ran a tracking experiment. A second experiment examines force control.",
    "authors": "Example", "url": "https://arxiv.org/abs/2501.98765", "pdf_url": "",
    "published": "", "updated": "", "categories": "cs.RO",
}
NON_ROBOT = dict(CONTROL, arxiv_id="openalex:W1001", title="A report on digital policy",
                 summary="Administrative policy in a valid dataset without robotics experiments.")


class RobotTopicTests(unittest.TestCase):
    def test_topic_is_separate_from_platform_and_has_evidence(self):
        directions, platforms = topics.classify(CONTROL)
        self.assertEqual((directions[0].label, directions[0].source),
                         ("运动建模与底层控制", "标题"))
        self.assertEqual(platforms[0].label, "机械臂")
        paper = {"title": "Vision‑Language‑Action with motion planning", "summary": "A humanoid robot was used."}
        self.assertEqual({item.label for item in topics.classify(paper)[0]},
                         {"机器人学习", "任务与运动规划"})
        self.assertEqual(topics.classify(paper)[1][0].source, "摘要")
        self.assertFalse(topics.classify(NON_ROBOT)[0])
        self.assertFalse(topics.matches_topic({"title": "Slamming a book"}, "定位与状态估计"))
        self.assertFalse(topics.classify({"title": "A humanoid robot"})[0])

    def test_search_seed_filtered_cards_and_offline_explanation(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {
            "AI4ROBOT_DATA_ROOT": root, "AI4ROBOT_RUNTIME": "local", "AI4ROBOT_LLM_ENABLED": "0",
        }), patch("collectors.arxiv_collector.fetch", return_value=[CONTROL]) as arxiv, \
             patch("collectors.openalex_collector.fetch", return_value=[NON_ROBOT]) as openalex, \
             patch("services.reading.summarize") as model:
            app = AppTest.from_file("app.py").run()
            app.sidebar.radio[0].set_value("文献阅读").run()
            next(s for s in app.selectbox if s.label == "技术方向").set_value("运动建模与底层控制")
            next(b for b in app.button if b.label == "手动搜索").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(arxiv.call_args.args[0], "robot motion control")
            self.assertEqual(openalex.call_args.args[0], "robot motion control")
            self.assertNotIn("paper-ai-"+NON_ROBOT["arxiv_id"], {button.key for button in app.button})
            app.button(key="paper-ai-"+CONTROL["arxiv_id"]).click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("方向 · 运动建模与底层控制（标题：impedance control）" in item.value for item in app.text))
            self.assertTrue(any("机器人平台 · 机械臂" in item.value for item in app.text))
            self.assertTrue(any("摘要原文片段" in item.value for item in app.caption))
            model.assert_not_called()

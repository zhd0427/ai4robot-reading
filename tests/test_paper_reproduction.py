import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from services import paper_service, reproduction_evidence, research_records


PAPER = dict(arxiv_id="2501.12345", version=1, title="Fruit picking with visual control",
             authors="Example", summary="A paper about picking fruit.", published="", updated="",
             categories="cs.RO", url="https://arxiv.org/abs/2501.12345",
             pdf_url="https://arxiv.org/pdf/2501.12345")
REPO = dict(id="41", name="lab/fruitbot", url="https://github.com/lab/fruitbot",
            paper_urls=[PAPER["url"]], license="MIT")
PAGE = ("We used a Universal Robots UR5e with a RealSense D435. "
        "Training used an NVIDIA RTX 4090 and 64 GB RAM. "
        "Code is available at https://github.com/lab/fruitbot/tree/v1.")


class ReproductionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, {"AI4ROBOT_DATA_ROOT": directory.name, "AI4ROBOT_RUNTIME": "local",
                                     "AI4ROBOT_LLM_ENABLED": "0"})
        env.start()
        self.addCleanup(env.stop)
        paper_service.save_papers([PAPER], explicit=True)

    def open_paper(self):
        app = AppTest.from_file("app.py").run()
        app.sidebar.radio[0].set_value("文献阅读").run()
        self.assertFalse(app.exception)
        return app

    def test_pdf_links_keep_exact_target_and_evidence_page(self):
        links, hardware = reproduction_evidence.paper_evidence(PAPER, [(4, PAGE)])
        self.assertEqual(links[0][0]["url"], REPO["url"]+"/tree/v1")
        self.assertEqual(links[0][0]["repo_url"], REPO["url"])
        self.assertIn("UR5e", hardware["机器人品牌／型号"]["quote"])
        self.assertEqual(hardware["主机性能（CPU／GPU）"]["source"], "PDF 第 4 页")
        self.assertIn("待核实", reproduction_evidence.hardware_markdown(hardware))
        self.assertFalse(reproduction_evidence.hardware_clues("We used a 64 GB dataset.", "摘要"))
        self.assertFalse(reproduction_evidence.paper_links(
            "Code is at https://127.0.0.1/app or https://lab.local/code"))

    def test_pdf_check_and_task_keep_hardware_separate_from_existing_reading(self):
        with patch("services.reproduction_evidence.scan_public_pdf", return_value=[(4, PAGE)]) as scan:
            app = self.open_paper()
            scan.assert_not_called()
            self.assertFalse(any("原文与精读" in t.label for t in app.tabs))
            self.assertTrue(app.button(key="zot-import-"+PAPER["arxiv_id"]))
            app.button(key="paper-check-pdf-"+PAPER["arxiv_id"]).click().run()
            scan.assert_called_once()
            self.assertFalse(app.exception)
            self.assertTrue(any("UR5e" in item.value for item in app.text))
            app.button(key=f"paper-reproduce-{PAPER['arxiv_id']}-{REPO['name']}").click().run()
            app.button(key="FormSubmitter:new-reproduction-新建记录").click().run()
            self.assertFalse(app.exception)
            task, = research_records.list_records("reproduction")
            self.assertIn("复现硬件条件", task["content"])
            self.assertIn("最低要求待核实", task["content"])
            self.assertIn("PDF 第 4 页", task["content"])

    def test_github_search_checks_reference_only_on_click(self):
        with patch("collectors.github_collector.fetch", return_value=[REPO]) as search, \
             patch("services.repo_evidence.inspect", return_value=dict(
                 REPO, hardware=reproduction_evidence.hardware_clues(PAGE,"仓库 README"))) as inspect:
            app = self.open_paper()
            app.button(key="paper-to-github-"+PAPER["arxiv_id"]).click().run()
            search.assert_not_called()
            app.button(key="paper-github-search-"+PAPER["arxiv_id"]).click().run()
            self.assertFalse(app.exception)
            search.assert_called_once()
            inspect.assert_called_once()
            self.assertTrue(any("README 引用了同一论文标识" in item.value for item in app.caption))
            self.assertTrue(any("仓库 README" in item.value for item in app.text))

    def test_no_github_match_offers_an_offline_agent_prompt(self):
        with patch("collectors.github_collector.fetch", return_value=[]):
            app = self.open_paper()
            app.button(key="paper-to-github-"+PAPER["arxiv_id"]).click().run()
            app.button(key="paper-github-search-"+PAPER["arxiv_id"]).click().run()
            app.button(key="paper-to-agent-"+PAPER["arxiv_id"]).click().run()
            self.assertFalse(app.exception)
            prompt, = [item.value for item in app.code if "复现前期核查" in item.value]
            self.assertIn("机器人品牌和型号", prompt)
            self.assertIn("RAM/显存", prompt)
            self.assertIn("不要运行仓库代码", prompt)
            self.assertIn(PAPER["url"], prompt)
            self.assertNotIn(PAPER["summary"], prompt)

import unittest
from services.paper_prompt import make_prompt
class PromptTests(unittest.TestCase):
    def test_prompt_uses_only_selected_metadata(self):
        s=make_prompt({'title':'机器人论文','authors':'A','summary':'Original abstract','url':'https://example.org/paper'})
        self.assertIn('机器人论文',s); self.assertIn('Original abstract',s); self.assertIn('推断',s); self.assertIn('不假装阅读了全文',s)
    def test_missing_abstract_is_explicit(self):
        self.assertIn('来源未提供摘要',make_prompt({'title':'Untitled'}))

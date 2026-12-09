import unittest
from services.node_status import local_status
class NodeTests(unittest.TestCase):
 def test_local(self):
  status=local_status(); self.assertTrue(status['hostname']); self.assertGreater(status['disk_total'],0); self.assertIn('未连接',status['remote'])

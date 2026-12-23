import unittest,queue
from unittest.mock import patch,AsyncMock
from fastapi.testclient import TestClient
from laya.orchestrator import api
class OrchestratorTests(unittest.TestCase):
 def test_gpu_admission(self):
  self.assertFalse(api.gpu_ready({},'qwen3:1.7b'))
  self.assertFalse(api.gpu_ready({'gpus':[{'total_mib':16000,'used_mib':15000,'utilization_percent':0}]},'qwen3:1.7b'))
  self.assertFalse(api.gpu_ready({'gpus':[{'total_mib':16000,'used_mib':0,'utilization_percent':90}]},'qwen3:1.7b'))
  self.assertTrue(api.gpu_ready({'gpus':[{'total_mib':16000,'used_mib':1000,'utilization_percent':0}]},'qwen3:1.7b'))
 def test_auth_required(self):
  with patch.object(api,'http',side_effect=RuntimeError()):
   self.assertEqual(TestClient(api.app).get('/status').status_code,401)
 def test_queue_restricts_model_and_fields(self):
  with patch.object(api,'identity',new=AsyncMock(return_value='test')),patch.object(api,'state',{}),patch.object(api,'queues',{'cpu':queue.Queue(8),'gpu':queue.Queue(8)}):
   client=TestClient(api.app)
   self.assertEqual(client.post('/jobs',json={'prompt':'status','model':'external'}).status_code,400)
   self.assertEqual(client.post('/jobs',json={'prompt':'status','path':'.env'}).status_code,400)
   result=client.post('/jobs',json={'prompt':'status','device':'cpu'})
   self.assertEqual(result.status_code,200)
   self.assertEqual(api.queues['cpu'].get_nowait()['prompt'],'status')
 def test_cross_site_denied(self):
  self.assertEqual(TestClient(api.app).post('/jobs',headers={'Origin':'https://example.org'},json={'prompt':'status'}).status_code,403)

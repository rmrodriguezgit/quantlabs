"""Explicit live CPU inference smoke test. Auth mock is local to TestClient."""
import time
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
from laya.orchestrator import api
def main():
 with patch.object(api,'identity',new=AsyncMock(return_value='smoke-test')):
  with TestClient(api.app) as client:
   response=client.get('/status'); assert response.status_code==200,response.text
   print('PASS MCP snapshot',flush=True)
   job=client.post('/jobs',json={'prompt':'Resume el estado del servidor en dos frases.','model':'qwen3:1.7b','device':'cpu'})
   assert job.status_code==200,job.text
   deadline=time.monotonic()+220
   while time.monotonic()<deadline:
    current=next(x for x in client.get('/jobs').json() if x['id']==job.json()['id'])
    if current['status'] in ('done','error'):
     assert current['status']=='done',current
     assert current['answer']
     print('PASS Ollama CPU inference with MCP evidence',flush=True)
     return
    time.sleep(3)
   raise AssertionError('Inference timed out')
if __name__=='__main__': main()

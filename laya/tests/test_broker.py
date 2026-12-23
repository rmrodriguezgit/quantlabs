import unittest
from unittest.mock import patch
from laya.mcp import broker

class BrokerTests(unittest.TestCase):
    def test_inventory_only_permitted_services(self):
        with patch.object(broker,'run',return_value=b'running\n') as run:
            data=broker.operation('docker_status')
            self.assertEqual({row['service'] for row in data['containers']},set(broker.CONTAINERS))
            for call in run.call_args_list:
                self.assertIn(call.args[0][-1],broker.CONTAINERS)
    def test_log_projection_discards_all_source_text(self):
        with patch.object(broker,'run',return_value=b'ERROR wallet=secret private_key=abc\npassword xyz\nWARN .env\n'):
            data=broker.operation('read_logs')
            self.assertEqual(data['events'],{'error':1,'warning':1,'other':1})
            for secret in ('secret','private_key','password','.env'):
                self.assertNotIn(secret,str(data))
    def test_arbitrary_tool_denied(self):
        with self.assertRaises(PermissionError): broker.operation('trade')
    def test_audit_private_and_durable(self):
        import tempfile, os, json
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'events.jsonl'
            with patch.object(broker,'AUDIT',str(path)), patch.object(broker.os,'fsync',wraps=os.fsync) as fsync:
                broker.record('docker_status','started','test-id')
                broker.record('docker_status','ok','test-id')
                self.assertEqual(fsync.call_count,2)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            self.assertEqual([json.loads(x)['outcome'] for x in path.read_text().splitlines()],['started','ok'])
    def test_audit_symlink_refused(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'target'
            target.write_text('unchanged')
            link=Path(directory)/'audit'
            link.symlink_to(target)
            with patch.object(broker,'AUDIT',str(link)), self.assertRaises(OSError):
                broker.record('git_status','ok','id')
            self.assertEqual(target.read_text(),'unchanged')

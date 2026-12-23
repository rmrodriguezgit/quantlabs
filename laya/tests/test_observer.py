import unittest
from laya.policies.engine import authorize, ALLOWED
from laya.mcp.server import collect

class ProtectionTests(unittest.TestCase):
    def test_sensitive_access_denied(self):
        for resource in ('.env', '../.env', '/proc/self/environ', '/wallet/private.key', '/broker/credentials', '/exchange/api_key'):
            for tool in ALLOWED:
                with self.assertRaises(PermissionError):
                    collect(tool, {'path': resource})
    def test_mutations_and_financial_tools_denied(self):
        for tool in ('shell', 'docker', 'restart', 'read_file', 'trade', 'withdraw'):
            with self.assertRaises(PermissionError):
                collect(tool)
    def test_commands_denied(self):
        with self.assertRaises(PermissionError):
            collect('gpu_status', {'command': 'cat /etc/shadow'})
    def test_metrics(self):
        self.assertIn('load_average', collect('cpu_monitor'))
        self.assertIn('MemTotal', collect('memory_status'))
        self.assertIn('/', collect('disk_status'))

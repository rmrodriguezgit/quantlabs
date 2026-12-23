import json, socket
from laya.mcp.broker import SOCKET

def request(tool, event='call'):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(35)
        client.connect(SOCKET)
        client.sendall(json.dumps({'tool':tool,'event':event}).encode()+b'\n')
        with client.makefile('rb') as stream:
            data=json.loads(stream.readline(65536))
    if 'error' in data: raise RuntimeError('Observer request unavailable')
    return data['result']

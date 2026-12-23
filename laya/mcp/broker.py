"""Fixed read-only host operations. Never returns raw logs or file names."""
import json, os, pwd, socketserver, subprocess, time, uuid, threading
from pathlib import Path

SOCKET = '/var/lib/quantlabs-observer-channel/broker.sock'
AUDIT = '/var/log/quantlabs-observer/events.jsonl'
CONTAINERS = ('quantlab_ollama', 'quantlab_llm', 'quant-ai-laya')
TOOLS = {'system_status','cpu_monitor','memory_status','disk_status','gpu_status','docker_status','read_logs','git_status'}

def run(args, **kwargs):
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT if 'logs' in args else subprocess.DEVNULL, env={'PATH':'/usr/bin:/bin','LANG':'C','GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_OPTIONAL_LOCKS':'0'}, **kwargs)
    timer = threading.Timer(8, proc.kill)
    timer.start()
    try:
        output = proc.stdout.read(65537)
        if len(output) > 65536:
            raise RuntimeError('Output limit exceeded')
        if proc.wait() != 0:
            raise RuntimeError('Collector unavailable')
        return output
    finally:
        timer.cancel()
        if proc.poll() is None: proc.kill()
        proc.wait()
        proc.stdout.close()

def record(tool, outcome, request_id):
    row = json.dumps({'timestamp': time.time(), 'request_id': request_id, 'tool': tool, 'outcome': outcome}) + '\n'
    fd = os.open(AUDIT, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'a') as out:
        out.write(row)
        out.flush()
        os.fsync(out.fileno())

def operation(tool):
    if tool == 'docker_status':
        rows=[]
        for name in CONTAINERS:
            try:
                state=run(['/usr/bin/docker','inspect','--format','{{.State.Status}}',name]).decode().strip()
                rows.append({'service':name,'state':state if state in ('created','running','paused','restarting','removing','exited','dead') else 'unknown'})
            except (RuntimeError, OSError):
                rows.append({'service':name,'state':'unavailable'})
        return {'containers':rows}
    if tool == 'read_logs':
        # Projection discards ALL source text, including unknown credential formats.
        raw=run(['/usr/bin/docker','logs','--tail','100','--since','10m','quantlab_ollama'])
        counts={'error':0,'warning':0,'other':0}
        for line in raw.splitlines():
            lower=line.lower()
            counts['error' if b'error' in lower else 'warning' if b'warn' in lower else 'other']+=1
        return {'service':'quantlab_ollama','window':'10m','maximum_lines':100,'events':counts,'raw_text_omitted':True}
    if tool == 'git_status':
        account=pwd.getpwnam('quantlab')
        raw=run(['/usr/bin/git','-c','core.fsmonitor=false','-c','core.hooksPath=/dev/null','-C','/home/quantlab/quantlab-ai-capital','status','--porcelain=v1','-z','--untracked-files=normal','--no-renames','--','laya/'],user=account.pw_uid,group=account.pw_gid,extra_groups=[])
        # Only aggregate tracked changes in the explicitly permitted subtree.
        return {'scope':'laya/','changed_entries':sum(bool(x) for x in raw.split(b'\0')),'untracked_included':True}
    raise PermissionError()

class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(10)
        request_id=uuid.uuid4().hex
        try:
            data=json.loads(self.rfile.readline(1025))
            if set(data) != {'tool','event'} or data['tool'] not in TOOLS or data['event'] not in ('call','started','ok','error'):
                raise ValueError()
            tool=data['tool']
            if data['event']=='call':
                if tool not in ('docker_status','read_logs','git_status'): raise ValueError()
                record(tool,'started',request_id)
                try:
                    result=operation(tool)
                except Exception:
                    record(tool,'error',request_id)
                    raise
                record(tool,'ok',request_id)
            else:
                record(tool,data['event'],request_id)
                result={'recorded':True}
            response={'result':result}
        except Exception:
            response={'error':'Observer request unavailable'}
        self.wfile.write(json.dumps(response).encode()+b'\n')

if __name__=='__main__':
    os.umask(0o077)
    Path(SOCKET).unlink(missing_ok=True)
    with socketserver.UnixStreamServer(SOCKET,Handler) as server:
        os.chown(SOCKET,0,pwd.getpwnam('quantlabs-observer').pw_gid)
        os.chmod(SOCKET,0o660)
        server.serve_forever()

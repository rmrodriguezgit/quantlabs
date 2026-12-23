import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from laya.policies.engine import authorize

def collect(tool, arguments=None):
    authorize(tool, arguments or {})
    if tool in ('docker_status', 'read_logs', 'git_status'):
        from laya.mcp.client import request
        return request(tool)
    if tool == 'cpu_monitor':
        return {'load_average': os.getloadavg(), 'logical_cpus': os.cpu_count()}
    if tool == 'memory_status':
        wanted = {'MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'}
        return {k: int(v.split()[0]) for k, v in (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines()) if k in wanted}
    if tool == 'disk_status':
        return {p: dict(zip(('total', 'used', 'free'), shutil.disk_usage(p))) for p in ('/',)}
    if tool == 'gpu_status':
        try:
            result = subprocess.run(['/usr/bin/nvidia-smi', '--query-gpu=memory.total,memory.used,utilization.gpu,temperature.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5, check=True, env={'PATH': '/usr/bin:/bin', 'LANG': 'C'})
            return {'gpus': [dict(zip(('total_mib', 'used_mib', 'utilization_percent', 'temperature_c'), [int(x.strip()) for x in row.split(',')])) for row in result.stdout.splitlines()]}
        except (OSError, subprocess.SubprocessError, ValueError):
            return {'available': False}
    return {name: collect(name) for name in ('cpu_monitor', 'memory_status', 'disk_status', 'gpu_status')}

def main():
    from fastmcp import FastMCP
    import logging
    logging.disable(logging.CRITICAL)  # Framework validation may include rejected inputs.
    mcp = FastMCP('quantlabs-mcp-observer')
    def register(name):
        def read_metrics() -> dict:
            """Read aggregate server metrics. No paths or commands accepted."""
            started = time.time()
            audit(name, started, 'started')
            try:
                result = collect(name)
            except Exception:
                audit(name, started, 'error')
                raise RuntimeError('Metric unavailable') from None
            audit(name, started, 'ok')
            return result
        mcp.tool(name=name)(read_metrics)
    for name in sorted(__import__('laya.policies.engine', fromlist=['ALLOWED']).ALLOWED):
        register(name)
    mcp.run(transport='stdio')

def audit(tool, started, outcome):
    from laya.mcp.client import request
    request(tool, outcome)

if __name__ == '__main__':
    main()

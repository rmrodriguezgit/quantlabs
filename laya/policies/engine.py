"""Observer capability boundary. No model-selected paths or commands."""
ALLOWED = frozenset({'docker_status', 'read_logs', 'git_status', 'system_status', 'cpu_monitor', 'memory_status', 'disk_status', 'gpu_status'})

def authorize(tool, arguments):
    if tool not in ALLOWED or arguments:
        raise PermissionError('Observer capability denied')

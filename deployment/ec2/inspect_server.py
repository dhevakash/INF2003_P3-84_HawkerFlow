"""Read-only EC2 host evidence without SSH client addresses or credentials."""
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import shutil
import subprocess
from urllib.request import Request, urlopen


def run(args):
    result = subprocess.run(args, capture_output=True, text=True)
    return {'exit_code': result.returncode, 'output': result.stdout.strip()}


memory = {line.split(':')[0]: int(line.split()[1]) * 1024
          for line in Path('/proc/meminfo').read_text().splitlines()
          if line.startswith(('MemTotal:', 'MemAvailable:', 'SwapTotal:', 'SwapFree:'))}
disk = shutil.disk_usage('/')
ssh = run(['sudo', '-n', 'sshd', '-T'])
allowed_keys = {'passwordauthentication', 'pubkeyauthentication', 'permitrootlogin',
                'kbdinteractiveauthentication', 'port', 'authenticationmethods'}
ssh_settings = {line.split()[0]: ' '.join(line.split()[1:]) for line in ssh['output'].splitlines()
                if line.split() and line.split()[0] in allowed_keys}
instance = {'status': 'unavailable'}
try:
    token_request = Request('http://169.254.169.254/latest/api/token', method='PUT',
                            headers={'X-aws-ec2-metadata-token-ttl-seconds': '60'})
    with urlopen(token_request, timeout=3) as response:
        token = response.read().decode()
    request = Request('http://169.254.169.254/latest/dynamic/instance-identity/document',
                      headers={'X-aws-ec2-metadata-token': token})
    with urlopen(request, timeout=3) as response:
        data = json.load(response)
    instance = {key: data.get(key) for key in ('region', 'instanceType', 'architecture')}
    instance['imds_v2_request_succeeded'] = True
except Exception as exc:
    instance['error_class'] = type(exc).__name__
result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'architecture': platform.machine(),
          'os_release': Path('/etc/os-release').read_text(), 'cpu_count': __import__('os').cpu_count(),
          'memory_bytes': memory, 'disk_bytes': {'total': disk.total, 'used': disk.used, 'free': disk.free},
          'instance': instance, 'ssh_settings': ssh_settings,
          'services': {name: run(['systemctl', 'is-active', name]) for name in ('ssh', 'docker', 'nginx')},
          'versions': {name: run(command) for name, command in {
              'python': ['python3', '--version'], 'kernel': ['uname', '-r']}.items()},
          'reboot_required': Path('/var/run/reboot-required').exists()}
print(json.dumps(result, indent=2))

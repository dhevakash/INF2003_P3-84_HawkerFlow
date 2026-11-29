"""Run a reviewed script over SSH stdin; never read or copy the private key."""
import argparse
import json
from pathlib import Path
import subprocess
from datetime import datetime, timezone


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--identity', type=Path, required=True)
    parser.add_argument('--host', required=True)
    parser.add_argument('--script', type=Path, required=True)
    parser.add_argument('--interpreter', choices=('bash', 'python3'), default='bash')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    payload = args.script.read_text(encoding='utf-8').replace('\r\n', '\n')
    command = ['ssh', '-i', str(args.identity), '-o', 'BatchMode=yes', '-o',
               'ConnectTimeout=12', '-o', 'StrictHostKeyChecking=yes', args.host,
               args.interpreter, '-s' if args.interpreter == 'bash' else '-']
    result = subprocess.run(command, input=payload.encode(), capture_output=True)
    # Only invoke this helper with scripts designed to produce redacted evidence.
    stdout = result.stdout.decode('utf-8', errors='replace')
    stderr = result.stderr.decode('utf-8', errors='replace')
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({'checked_at_utc': datetime.now(timezone.utc).isoformat(),
                                          'script': args.script.as_posix(), 'exit_code': result.returncode,
                                          'stdout': stdout, 'stderr': stderr}, indent=2) + '\n', encoding='utf-8')
    print(stdout, end='')
    if stderr:
        print(stderr, end='')
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()

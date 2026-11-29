"""SSH-stream a consistent production SQL dump into an encrypted local TAR.

No plaintext backup, database credential or SQL record is printed or saved locally.
The existing local AES-GCM helper/key is reused; application dependencies unchanged.
"""
import argparse
from datetime import datetime,timezone
import hashlib,io,json
from pathlib import Path
import shlex,subprocess,sys,tarfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--identity',type=Path,required=True)
    parser.add_argument('--host',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    dump='export MYSQL_PWD="$(cat /run/secrets/mariadb_root_password)"; exec mariadb-dump --user=root --single-transaction --quick --routines --triggers --events --hex-blob --default-character-set=utf8mb4 hawkerflow'
    remote='sudo docker exec hawkerflow_production-mariadb-1 sh -c '+shlex.quote(dump)
    started=datetime.now(timezone.utc).isoformat()
    result=subprocess.run(['ssh','-i',str(args.identity),'-o','BatchMode=yes','-o','ConnectTimeout=12',
                           '-o','StrictHostKeyChecking=yes',args.host,remote],capture_output=True)
    if result.returncode or not result.stdout:
        raise SystemExit('Production dump failed; SQL and diagnostic contents withheld.')
    manifest={'started_at_utc':started,'completed_at_utc':datetime.now(timezone.utc).isoformat(),
              'source':'Production MariaDB; single transaction logical dump; not system users',
              'sql_file':'hawkerflow_production.sql','sql_bytes':len(result.stdout),
              'sql_sha256':hashlib.sha256(result.stdout).hexdigest()}
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w') as archive:
        for name,data in [('hawkerflow_production.sql',result.stdout),('manifest.json',json.dumps(manifest,indent=2).encode())]:
            info=tarfile.TarInfo(name); info.size=len(data); info.mode=0o600
            archive.addfile(info,io.BytesIO(data))
    encrypted=subprocess.run([sys.executable,'-m','scripts.encrypt_deployment_backup','--stdin-tar','--output',str(args.output)],
                             input=buffer.getvalue(),capture_output=True)
    if encrypted.returncode: raise SystemExit('Backup encryption failed; contents withheld.')
    print(encrypted.stdout.decode(),end='')


if __name__=='__main__': main()

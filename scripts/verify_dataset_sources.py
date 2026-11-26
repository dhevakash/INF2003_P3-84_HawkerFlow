"""Verify supplied datasets against official downloads, retaining hashes, not extra copies.

Requires curl with normal TLS verification. No credentials or API keys are used.
"""
import csv
import io
import json
import subprocess
import zipfile
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UCI = 'https://archive.ics.uci.edu/static/public/331/sentiment+labelled+sentences.zip'
NEA = 'https://data.gov.sg/api/action/datastore_search?resource_id=d_68a42f09f350881996d83f9cd73ab02f&limit=1000'


def fetch(url):
    return subprocess.check_output(['curl', '--fail', '--silent', '--show-error', '--location', '--max-time', '60', url])


def main():
    archive = fetch(UCI)
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        filename = next(n for n in source.namelist() if n.endswith('/yelp_labelled.txt') and not n.startswith('__MACOSX'))
        yelp = source.read(filename)
    supplied = ROOT/'data/raw/uci_yelp_labelled.txt'
    nea_bytes = fetch(NEA)
    official = json.loads(nea_bytes)['result']['records']
    nea_path = ROOT/'data/raw/nea_hawker_centres.csv'
    with nea_path.open(encoding='utf-8-sig', newline='') as stream:
        local = list(csv.DictReader(stream))
    report = {'verified_at': datetime.now(timezone.utc).isoformat(),
              'yelp': {'url': UCI, 'archive_sha256': sha256(archive).hexdigest(),
                       'official_member_sha256': sha256(yelp).hexdigest(),
                       'local_sha256': sha256(supplied.read_bytes()).hexdigest(),
                       'all_lines_match': yelp.decode('utf-8').splitlines() == supplied.read_text(encoding='utf-8').splitlines(),
                       'comparison': 'Original line content/order preserved; newline encoding ignored.'},
              'nea': {'url': NEA, 'response_sha256': sha256(nea_bytes).hexdigest(),
                      'local_sha256': sha256(nea_path.read_bytes()).hexdigest(),
                      'official_rows': len(official), 'local_rows': len(local),
                      'all_records_match': len(local) == len(official) == 107 and
                       all(any(all(str(r.get(k)) == v for k, v in row.items()) for r in official) for row in local)}}
    (ROOT/'evidence/dataset_sources.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if not report['yelp']['all_lines_match'] or not report['nea']['all_records_match']:
        raise RuntimeError('Official source comparison failed; inspect dataset_sources.json.')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

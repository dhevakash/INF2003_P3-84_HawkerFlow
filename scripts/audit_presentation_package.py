"""Offline audit of Git-index evidence availability and possible secret exposure.

Reads staged blobs, not just .gitignore. Never prints matching secret values.
Local runtime secret files, when present, are compared in memory only.
"""
import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
CURATED = ('README.md', 'docs/TEAM_SETUP.md', 'evidence/EVIDENCE_INDEX.md',
           'docs/MASTER_TECHNICAL_EVALUATION.md', 'docs/FINAL_PERFORMANCE_EVIDENCE.md',
           'docs/MONGODB_COMPASS_GUIDE.md', 'docs/ACADEMIC_REQUIREMENTS_AUDIT.md',
           'evidence/PHASE5E_COMPLETION.md')
DIAGRAMS = ('relational-erd', 'relational-sales-points', 'relational-stock',
            'mongo-reviews', 'mongo-profiles', 'mongo-external_examples',
            'system-architecture', 'cross-database-relationships')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def blobs():
    entries = [row.split(maxsplit=3) for row in git('ls-files', '--stage').decode().splitlines()]
    process = subprocess.Popen(['git', 'cat-file', '--batch'], cwd=ROOT,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for mode, oid, stage, name in entries:
            if stage != '0':
                raise RuntimeError('Unmerged index entries exist; stop before release.')
            process.stdin.write((oid + '\n').encode())
            process.stdin.flush()
            header = process.stdout.readline().split()
            size = int(header[-1])
            body = process.stdout.read(size)
            assert process.stdout.read(1) == b'\n'
            yield name, body
    finally:
        process.stdin.close()
        process.stdout.close()
        process.wait()


def runtime_secret_values():
    values = set()
    directory = ROOT / 'secrets'
    for path in directory.rglob('*') if directory.exists() else ():
        if not path.is_file() or path.suffix.lower() in {'.pem', '.key', '.pfx', '.p12'}:
            continue
        value = path.read_bytes().strip()
        if len(value) < 12:
            continue
        values.add(value)
        try:
            parsed = urlsplit(value.decode())
            if parsed.password:
                password = unquote(parsed.password).encode()
                if len(password) >= 12:
                    values.add(password)
        except (ValueError, UnicodeError):
            pass
    dotenv = ROOT / '.env'
    if dotenv.exists():
        for line in dotenv.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip() or line.lstrip().startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            if not any(label in key.upper() for label in ('PASSWORD', 'SECRET', 'TOKEN', 'MONGO_URI', 'DATABASE_URL')):
                continue
            value = value.strip().strip('\"\x27').encode()
            if len(value) >= 12:
                values.add(value)
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('evidence/team_release_audit.json'))
    args = parser.parse_args()
    staged = dict(blobs())
    secret_values = runtime_secret_values()
    findings, example_uri_files = [], []
    private_key = re.compile(rb'(?m)^-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----')
    token = re.compile(rb'eyJ[A-Za-z0-9_-]{30,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}')
    aws_key = re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b')
    connection_uri = re.compile(r'(?:mongodb(?:\+srv)?|mysql\+pymysql)://[^\s\x22\x27`<>]+')
    for name, raw in staged.items():
        lower = name.lower()
        if (lower.startswith(('secrets/', 'backups/', '.venv/', '.aws/', '.ssh/')) or
                any(part in lower.split('/') for part in ('__pycache__', 'node_modules', '.pytest_cache')) or
                lower.endswith(('.pem', '.key', '.pfx', '.p12', '.sqlite', '.sqlite3', '.archive', '.archive.gz', '.dump', '.sql.gz', '.log')) or
                (Path(name).name.startswith('.env') and Path(name).name != '.env.example')):
            findings.append({'file': name, 'kind': 'forbidden_path'})
        if any(value in raw for value in secret_values):
            findings.append({'file': name, 'kind': 'exact_runtime_secret_match'})
        if private_key.search(raw):
            findings.append({'file': name, 'kind': 'private_key_material'})
        if token.search(raw):
            findings.append({'file': name, 'kind': 'literal_jwt_candidate'})
        if aws_key.search(raw):
            findings.append({'file': name, 'kind': 'aws_access_key_candidate'})
        if Path(name).suffix.lower() in {'.png', '.jpg', '.jpeg', '.woff', '.woff2'}:
            continue
        text = raw.decode('utf-8-sig', errors='replace')
        if lower.endswith('.json'):
            secret_keys = {'password', 'password_hash', 'jwt_secret', 'access_token',
                           'refresh_token', 'mongo_uri', 'database_url', 'connection_string'}
            def private_fields(value):
                if isinstance(value, dict):
                    for key, child in value.items():
                        if key.lower() in secret_keys and isinstance(child, str) and child:
                            yield key
                        yield from private_fields(child)
                elif isinstance(value, list):
                    for child in value:
                        yield from private_fields(child)
            if any(private_fields(json.loads(text))):
                findings.append({'file': name, 'kind': 'private_scalar_field_in_json'})
        for candidate in connection_uri.findall(text):
            parsed = urlsplit(candidate)
            if not parsed.netloc or candidate.endswith('://'):
                continue
            host = (parsed.hostname or '').lower()
            # Explicitly public localhost/test examples; never allow an Atlas SRV host.
            constructed_template = name == 'app/config.py' and '{' in candidate
            fixed_unit_fixture = (name == 'tests/test_atlas_connection.py' and host == 'cluster.mongodb.net'
                                  and parsed.username in {None, 'user'} and parsed.password in {None, 'password'})
            example = (constructed_template or fixed_unit_fixture or host in {'mongo', 'mariadb', 'localhost', '127.0.0.1', 'db', 'test'} or
                       host.endswith(('.invalid', '.test', '.example')) or
                       host in {'example', 'host'})
            if example:
                example_uri_files.append(name)
            else:
                findings.append({'file': name, 'kind': 'non_example_connection_uri'})
    missing = []
    for name in CURATED:
        if name not in staged:
            missing.append({'file': name, 'target': 'document_missing_from_index'})
            continue
        for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)', staged[name].decode('utf-8-sig')):
            target = target.split('#', 1)[0]
            if not target or '://' in target or target.startswith('mailto:'):
                continue
            resolved = (ROOT / Path(name).parent / target).resolve()
            try:
                relative = resolved.relative_to(ROOT).as_posix().rstrip('/')
            except ValueError:
                missing.append({'file': name, 'target': 'outside_repository'})
                continue
            if relative not in staged and not any(p.startswith(relative + '/') for p in staged):
                missing.append({'file': name, 'target': relative})
    diagrams = all(f'docs/diagrams/{name}.{ext}' in staged
                   for name in DIAGRAMS for ext in ('dot', 'svg', 'png'))
    charts = all(f'evidence/phase{phase}_{name}.{ext}' in staged for phase, names in (
        ('4b', ('scalability', 'index_effect')), ('4c', ('crud', 'analytics', 'api')),
        ('5d', ('operations', 'api', 'scalability'))) for name in names for ext in ('svg', 'png'))
    statistics = json.loads(staged['evidence/phase5e_evidence_verification.json'])
    sources_match = all('evidence/' + name in staged and
                        hashlib.sha256(staged['evidence/' + name]).hexdigest() == digest
                        for name, digest in statistics['source_sha256'].items())
    yelp_rows = [line.rsplit('\t', 1) for line in
                 staged['data/raw/uci_yelp_labelled.txt'].decode('utf-8-sig').splitlines()]
    label_counts = dict(Counter(row[1] for row in yelp_rows))
    names = next(ast.literal_eval(node.value) for node in ast.parse(staged['app/demo_data.py']).body
                 if isinstance(node, ast.Assign) and any(
                     isinstance(target, ast.Name) and target.id == 'CUSTOMER_NAMES' for target in node.targets))
    seed_emails = [name.lower().replace(' ', '.') + '@hawkerflow.local' for name in names]
    result = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'scope': 'Complete Git index; offline; no database/SSH/benchmark operations',
              'indexed_files_scanned': len(staged), 'runtime_secret_values_compared': len(secret_values),
              'findings': findings, 'missing_curated_links_in_git_index': missing,
              'eight_diagrams_source_svg_png': diagrams, 'eight_chart_pairs': charts,
              'measurement_layers': statistics['total_layer_observations'],
              'yelp_source_rows': len(yelp_rows), 'yelp_label_counts': label_counts,
              'yelp_distinct_texts': len({row[0] for row in yelp_rows}),
              'fictional_customer_names': len(names), 'unique_name_based_seed_emails': len(set(seed_emails)),
              'all_raw_sources_match_verified_hashes': sources_match,
              'public_development_or_test_uri_files_reviewed': sorted(set(example_uri_files)),
              'known_example_note': 'Existing public local-demo defaults and test placeholders are not production secrets; production requires mounted unique secret files.'}
    result['passed'] = (not findings and not missing and diagrams and charts and sources_match and statistics['passed']
                        and len(yelp_rows) == 1000 and label_counts == {'0': 500, '1': 500}
                        and len(names) == len(set(seed_emails)) == 50)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()

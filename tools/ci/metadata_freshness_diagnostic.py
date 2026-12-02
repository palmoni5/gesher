"""Fork-only measurement of exact current-attempt GitHub job metadata."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import time


HEADERS = {'date', 'age', 'etag', 'cache-control', 'vary', 'x-cache', 'x-cache-hits',
           'x-github-request-id', 'last-modified', 'x-poll-interval', 'via',
           'x-ratelimit-remaining'}
JOB_FIELDS = ('id', 'name', 'workflow_name', 'run_id', 'run_attempt', 'head_sha',
              'status', 'conclusion', 'started_at', 'completed_at', 'url')
RUN_FIELDS = ('id', 'run_attempt', 'head_sha', 'name', 'path', 'status', 'conclusion',
              'created_at', 'updated_at', 'run_started_at')
RECORDS = []


def read(label, endpoint, no_cache=False):
    command = ['gh', 'api', '--method', 'GET', '--include']
    if no_cache:
        command += ['-H', 'Cache-Control: no-cache', '-H', 'Pragma: no-cache']
    command += ['--', f'https://api.github.com/{endpoint}']
    result = subprocess.run(command, capture_output=True, timeout=45)
    if result.returncode:
        raise RuntimeError(f'{label}: gh exit {result.returncode}; {result.stderr.decode(errors="replace")[:300]}')
    parts = re.split(rb'\r?\n\r?\n', result.stdout, maxsplit=1)
    if len(parts) != 2 or not re.fullmatch(rb'HTTP/\S+ 200(?: [^\r\n]*)?', parts[0].splitlines()[0]):
        raise RuntimeError(f'{label}: invalid successful response framing')
    headers = {}
    for line in parts[0].splitlines()[1:]:
        name, separator, value = line.partition(b':')
        if separator and name.decode('ascii').lower() in HEADERS:
            headers[name.decode('ascii').lower()] = value.decode('ascii', errors='replace').strip()
    return json.loads(parts[1]), {'label': label, 'no_cache': no_cache, 'endpoint': endpoint,
        'observed_at': datetime.now(timezone.utc).isoformat(), 'headers': headers}


def context():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('Actual CI token measurement only')
    return {'repo': os.environ['GITHUB_REPOSITORY'], 'run': int(os.environ['GITHUB_RUN_ID']),
            'attempt': int(os.environ['GITHUB_RUN_ATTEMPT']), 'head': os.environ['GITHUB_SHA'],
            'repo_id': int(os.environ['GITHUB_REPOSITORY_ID']), 'workflow': os.environ['GITHUB_WORKFLOW']}


def verify_job(row, expected, producer_id=None):
    if (type(row.get('id')) is not int or row['id'] < 1 or row.get('name') != 'metadata-producer'
            or row.get('workflow_name') != expected['workflow']
            or row.get('run_id') != expected['run'] or row.get('head_sha') != expected['head']
            or row.get('run_attempt') != expected['attempt']
            or producer_id is not None and row['id'] != producer_id):
        raise RuntimeError('Exact producer identity mismatch: ' + json.dumps({k: row.get(k) for k in JOB_FIELDS}))


def observe(expected, producer_id=None, no_cache=False, label=''):
    base = f'repos/{expected["repo"]}/actions/runs/{expected["run"]}'
    run, report = read(label + 'run', base, no_cache)
    if (run.get('id') != expected['run'] or run.get('head_sha') != expected['head']
            or run.get('run_attempt') != expected['attempt'] or run.get('name') != expected['workflow']
            or run.get('path') != '.github/workflows/ci.yml'
            or run.get('repository', {}).get('id') != expected['repo_id']
            or run.get('repository', {}).get('full_name') != expected['repo']
            or run.get('head_repository', {}).get('id') != expected['repo_id']):
        raise RuntimeError('Exact run identity mismatch')
    report['run'] = {k: run.get(k) for k in RUN_FIELDS}
    RECORDS.append(report)
    inventory, report = read(label + 'attempt-inventory',
        f'{base}/attempts/{expected["attempt"]}/jobs?per_page=100&page=1', no_cache)
    if type(inventory.get('total_count')) is not int or inventory['total_count'] > 100 or len(inventory.get('jobs', [])) != inventory['total_count']:
        raise RuntimeError('Diagnostic inventory is incomplete')
    rows = [r for r in inventory['jobs'] if r.get('name') == 'metadata-producer']
    if len(rows) != 1:
        raise RuntimeError('Diagnostic producer is missing or ambiguous')
    row = rows[0]
    verify_job(row, expected, producer_id)
    report['total_count'] = inventory['total_count']
    report['job'] = {k: row.get(k) for k in JOB_FIELDS}
    RECORDS.append(report)
    detail, report = read(label + 'exact-job', f'repos/{expected["repo"]}/actions/jobs/{row["id"]}', no_cache)
    verify_job(detail, expected, row['id'])
    report['job'] = {k: detail.get(k) for k in JOB_FIELDS}
    RECORDS.append(report)
    for value in RECORDS[-3:]:
        print('METADATA_OBSERVATION ' + json.dumps(value, sort_keys=True), flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['prime', 'consume'])
    parser.add_argument('--producer-id', type=int)
    args = parser.parse_args()
    expected = context()
    try:
        measure(args, expected)
    finally:
        Path('metadata-observations.json').write_text(json.dumps({'expected': expected, 'records': RECORDS}, indent=2), encoding='utf8')


def measure(args, expected):
    if args.phase == 'prime':
        row = observe(expected, label='prime-')
        if row.get('status') not in ('queued', 'in_progress') or row.get('conclusion') is not None:
            raise RuntimeError('Priming missed the active producer; no cache experiment established')
        # Re-prime within the observed 60-second cache lifetime before the
        # 90-second producer finishes. This wait is CI background measurement.
        time.sleep(50)
        row = observe(expected, row['id'], label='prime-late-')
        if row.get('status') not in ('queued', 'in_progress') or row.get('conclusion') is not None:
            raise RuntimeError('Late priming missed the active producer; no cache experiment established')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf8') as out:
            out.write(f'producer_id={row["id"]}\n')
        # Retain the observer's own token across completion: a consumer gets a
        # different job token and need not share an Authorization-varying cache.
        # These observations never assert a completion that the API did not show.
        time.sleep(35)
        observe(expected, row['id'], label='observer-after-producer-normal-')
        observe(expected, row['id'], no_cache=True, label='observer-after-producer-no-cache-')
    else:
        if not args.producer_id:
            raise RuntimeError('The primed exact producer ID is required')
        for sample in range(2):
            observe(expected, args.producer_id, label=f'consumer-{sample}-normal-')
            observe(expected, args.producer_id, no_cache=True, label=f'consumer-{sample}-no-cache-')
            if sample == 0:
                time.sleep(35)
    print('METADATA_DIAGNOSTIC_COMPLETE phase=' + args.phase + ' records=' + str(len(RECORDS)), flush=True)


if __name__ == '__main__':
    main()

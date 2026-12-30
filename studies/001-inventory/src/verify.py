"""Reconstruct all inputs, replay selection, rescore replies and verify timings."""
import csv
import hashlib
import io
import json
import math
import re
import statistics
import sys
from pathlib import Path

import evidence
from inventory import DATA, FIELDS, LAYOUTS, RUNTIME, make, rank


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read(method, key):
    return json.loads((DATA / method / (key + '.json')).read_text())


def score(answer, expected):
    labels = re.findall(r'[a-z]+-\d{3}', answer)
    return (sum(a == b for a, b in zip(labels, expected)),
            labels == expected, answer == ', '.join(expected))


def check(n, seed):
    key = f'{n}-{seed}'
    pi = read('pi', key)
    short = read('shortlist', key)
    intro, body, end = make(n, seed)
    reduced, lines = rank(intro, body, end)
    source_hash = sha(intro + body + end)
    assert source_hash == pi['source_sha256'] == short['prompt_sha256']
    assert pi['inventory_sha256'] == sha(body)
    assert len(body.encode()) == pi['inventory_bytes']
    assert sha(reduced) == short['short_sha256'] and lines == short['numbered_lines']
    assert len(lines) == 8 and 210 <= short['short_tokens'] <= 215
    assert n == short['tokens'] == pi['source_tokens']
    assert seed == short['seed'] == pi['seed']
    assert short['positions'] == pi['source_positions']
    assert pi['model_sha256'] == RUNTIME['model_sha256']
    for path in ('m1_pi.py', 'local-agent/pi-worker.py', 'local-agent/pi-scope.ts'):
        file = Path(__file__).parent / path
        assert sha(file.read_text()) == pi['sources'][file.name]
    assignments = evidence.assignments(body, FIELDS)
    assert all(r['state'] == 'verified' and len(r['lines']) == 1 for r in assignments)
    expected = [r['value'] for r in assignments]
    assert expected == pi['expected'] == short['expected']
    assert short['verification'] == evidence.compare(
        body, FIELDS, [s.strip() for s in short['actual'].split(',')])
    assert all(row['match'] for row in short['verification'])
    response = pi['response']
    assert response['calls'] == [{'tool': 'grep', 'status': 'ok'}]
    assert response['answer_source'] == 'model' and response['patch'] == ''
    assert score(response['answer'], expected) == (
        pi['score']['positions_correct'], pi['score']['in_order'], pi['score']['exact'])
    assert score(short['actual'], expected)[2] == short['exact']
    rows = []

    def record(method, seconds, answer, prompt_tokens):
        assert math.isfinite(seconds) and seconds > 0
        slots, ordered, exact = score(answer, expected)
        rows.append(dict(source_tokens=n, seed=seed, method=method,
                         input_tokens=prompt_tokens, seconds=round(seconds, 5),
                         correct_positions=slots, in_order=ordered, exact=exact,
                         expected=', '.join(expected), answer=answer))

    if seed == 2718:
        full = read('full', key)
        assert full['seed'] == seed and full['sha256'] == RUNTIME['model_sha256']
        assert full['prompt_sha256'] == source_hash and full['expected'] == expected
        assert full['positions'] == short['positions'] and full['tokens_evaluated'] == n
        assert full['context'] == ((n + 319) // 256) * 256
        log = (DATA / 'full' / (key + '.log')).read_text()
        timing = re.search(r'prompt eval time\s*=\s*([\d.]+) ms /\s*(\d+) tokens', log)
        assert int(timing[2]) == n
        assert math.isclose(float(timing[1]) / 1000, full['prompt_seconds'])
        assert full['seconds'] >= full['prompt_seconds']
        assert int(re.search(r'n_ctx_seq\s*=\s*(\d+)', log)[1]) == full['context']
        assert float(re.search(r'CPU KV buffer size\s*=\s*([\d.]+)', log)[1]) == full['context'] * 112 / 1024
        assert score(full['actual'], expected)[1:] == (full['correct_order'], full['strict_match'])
        record('full', full['seconds'], full['actual'], n)
    record('pi', pi['seconds'], response['answer'], '')
    record('shortlist', short['extraction_seconds'] + short['completion_seconds'],
           short['actual'], short['short_tokens'])
    return rows


def main():
    if not __debug__:
        raise RuntimeError('Run without -O so every assertion is checked')
    assert sha(Path(evidence.__file__).read_text()) == RUNTIME['code']['evidence.py']
    assert RUNTIME['sizes'] == [8192, 32768, 65536, 131072, 200000]
    assert RUNTIME['seeds'] == list(range(2718, 2723))
    assert set(LAYOUTS) == {f'{n}-{s}' for n in RUNTIME['sizes'] for s in RUNTIME['seeds']}
    rows = [r for n in RUNTIME['sizes'] for s in RUNTIME['seeds'] for r in check(n, s)]
    assert len(rows) == 55
    for method in ['full', 'pi', 'shortlist']:
        group = [r for r in rows if r['method'] == method]
        assert len(group) == len(list((DATA / method).glob('*.json')))
        exact = sum(r['exact'] for r in group)
        ordered = sum(r['in_order'] for r in group)
        print(f'{method:10} {ordered}/{len(group)} in order, {exact}/{len(group)} exact', file=sys.stderr)
        if method != 'full':
            assert ordered == 25
            print('  200K median (s)', statistics.median(r['seconds'] for r in group
                                                        if r['source_tokens'] == 200000), file=sys.stderr)
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    if sys.argv[1:] == ['--csv']:
        print(f.getvalue(), end='')
    else:
        assert not sys.argv[1:]
        assert (DATA / 'results.csv').read_text() == f.getvalue()
        print('Verified 25 source prompts, 25 short prompts, 5 performance logs and 55 CSV rows.')


if __name__ == '__main__':
    main()

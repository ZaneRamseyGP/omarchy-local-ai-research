"""Run one synthetic inventory offline. Results go to stdout, never into the archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from time import monotonic

import evidence
from inventory import DATA, FIELDS, RUNTIME, make, rank
from verify import score, sha


def digest(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


def available():
    text = Path('/proc/meminfo').read_text()
    return int(re.search(r'MemAvailable:\s+(\d+)', text)[1]) * 1024


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('method', choices=['fields', 'shortlist', 'full', 'pi'])
    p.add_argument('--size', type=int, default=200000, choices=RUNTIME['sizes'])
    p.add_argument('--seed', type=int, default=2718, choices=RUNTIME['seeds'])
    p.add_argument('--bin', type=Path, help='Directory containing llama.cpp executables')
    p.add_argument('--model', type=Path, help='Path to the pinned GGUF file')
    a = p.parse_args()
    key = f'{a.size}-{a.seed}'
    intro, body, end = make(a.size, a.seed)
    full = intro + body + end
    ref = json.loads((DATA / 'shortlist' / (key + '.json')).read_text())
    if sha(full) != ref['prompt_sha256']:
        p.error('source hash mismatch')
    result = dict(method=a.method, size=a.size, seed=a.seed, source_sha256=sha(full))
    if a.method == 'fields':
        start = monotonic()
        records = evidence.assignments(body, FIELDS)
        elapsed = monotonic() - start
        if not all(r['state'] == 'verified' for r in records):
            p.error('missing or conflicting fields')
        answer = ', '.join(r['value'] for r in records)
    else:
        if not a.bin or not a.model:
            p.error('inference requires --bin and --model')
        binary, model = a.bin.resolve(), a.model.resolve()
        if digest(model) != RUNTIME['model_sha256']:
            p.error('use the pinned model described in data/runtime.json')
        result.update(model_sha256=RUNTIME['model_sha256'])
        if a.method == 'pi':
            import m1_pi
            pi = json.loads((DATA / 'pi' / (key + '.json')).read_text())
            result['server_sha256'] = digest(binary / 'llama-server')
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'inventory.txt'
                path.write_bytes(body.encode())
                start = monotonic()
                request = m1_pi.request(pi['task'], [], [], search=[path])
                response = m1_pi.launch(request, binary, model)
                elapsed = monotonic() - start
            if (response['answer_source'] != 'model' or response['patch'] or
                    response['calls'] != [{'tool': 'grep', 'status': 'ok'}]):
                p.error('Pi did not use the expected single grep call')
            result['calls'] = response['calls']
            answer = response['answer']
        else:
            exe = binary / 'llama-completion'
            ver = subprocess.check_output([exe, '--version'], stderr=subprocess.STDOUT)
            if b'37ef73b56' not in ver:
                p.error('expected llama.cpp revision 37ef73b56')
            result.update(executable_sha256=digest(exe), threads=4)
            ctx = ((a.size + 319) // 256) * 256 if a.method == 'full' else 8192
            if available() < ctx * 112 * 1024 + model.stat().st_size + (15 << 30):
                p.error('insufficient available memory including a 12 GiB reserve')
            prep = 0
            prompt = full
            count = a.size
            if a.method == 'shortlist':
                start = monotonic()
                prompt, lines = rank(intro, body, end)
                prep = monotonic() - start
                if sha(prompt) != ref['short_sha256'] or lines != ref['numbered_lines']:
                    p.error('selection differs from the recorded input')
                count = ref['short_tokens']
                result.update(lines=lines, extraction_seconds=prep)
            cmd = [exe, '--offline', '-m', model, '-dev', 'none', '-ngl', '0', '-t', '4',
                   '-c', str(ctx), '-n', '64', '--temp', '0', '--no-warmup', '--no-escape',
                   '--no-display-prompt', '-no-cnv', '--color', 'off', '--perf', '--log-verbosity', '4']
            if a.method == 'full':
                cmd += ['-tb', '4', '--seed', str(a.seed), '-fa', 'on', '--no-context-shift']
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'prompt'
                # This version of llama-completion strips one terminal newline.
                path.write_bytes(prompt.encode() + b'\n')
                start = monotonic()
                with subprocess.Popen([*cmd, '-f', path], stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                      env={'PATH': '/usr/bin', 'HOME': folder, 'LANG': 'C.UTF-8'}) as child:
                    try:
                        while True:
                            try:
                                stdout, log = child.communicate(timeout=1)
                                break
                            except subprocess.TimeoutExpired:
                                if available() < 12 << 30 or monotonic() - start > 46800:
                                    raise RuntimeError('memory reserve or time limit reached')
                    except BaseException:
                        child.kill()
                        child.communicate()
                        raise
                elapsed = monotonic() - start + prep
            check = re.search(r'prompt eval time\s*=\s*[\d.]+ ms /\s*(\d+) tokens', log)
            if child.returncode or not check or int(check[1]) != count:
                p.error('completion failed or the measured prompt length differs')
            result['tokens_evaluated'] = count
            answer = stdout.strip().removesuffix('[end of text]').strip()
    slots, ordered, exact = score(answer, ref['expected'])
    result.update(answer=answer, correct_positions=slots, in_order=ordered,
                  exact=exact, seconds=round(elapsed, 5))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

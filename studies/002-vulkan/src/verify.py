"""Rebuild the two paired tables from the public records. No device or model needed."""
from pathlib import Path
from statistics import median
import csv
import difflib
import hashlib
import io
import json
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
MODEL = '858fcf2a39dc73b26dd86592cb0a5f949b59d1edb365d1dea98e46b02e955e56'
PROJECTOR = 'cd5a851d3928697fa1bd76d459d2cc409b6cf40c9d9682b2f5c8e7c6a9f9630f'
KEYS = ['5928', '3615', '8031', '2794', '6427', '1985']
CASES = ['initial', 'lookup', 'confirmed', 'preview']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(group, name):
    return json.loads((DATA / group / (name + '.json')).read_text())


def stats(row, gpu):
    assert row['exit'] == 0 and not row.get('stopped')
    assert row['cpu_list'] == '0,1' and row['on_ac'] and row['refusal_delta'] == 0
    assert row['sample_count'] > 5 and row['peak_cpu_mC'] < 86000 and row['peak_gpu_mC'] < 80000
    assert row['render_fd'] is gpu
    assert 0 < row['first_output_s'] <= row['wall_s']
    peak = row['drm_peaks']
    if gpu:
        assert peak['drm-driver'] == 'aurora' and peak['drm-engine-compute_ns'] > 0
        assert peak['drm-resident-system'] > 0
    else:
        assert not peak
    return peak


def text():
    rows = []
    template = None
    for i, key in enumerate(KEYS):
        for device in ['cpu', 'vulkan']:
            gpu = device == 'vulkan'
            row = load('text', device + '-' + key)
            assert row['key'] == key and row['gpu'] is gpu
            assert row['inputs']['model'] == MODEL and row['inputs']['kernel'] == '7.3.0-22-1-ARCH'
            assert row['stdout'].split('[end of text]')[0].strip() == key
            assert digest(row['stdout'].encode()) == row['stdout_sha256']
            peak = stats(row['runtime'], gpu)
            args = row['args'].copy()
            assert key in args[-1]
            args[-1] = args[-1].replace(key, 'LABEL')
            for option, value in [('-dev', 'Vulkan0' if gpu else 'none'), ('-ngl', '99' if gpu else '0')]:
                ix = args.index(option) + 1
                assert args[ix] == value
                args[ix] = '*'
            if template is None:
                template = args
            assert template == args
            log = '\n'.join(row['stderr'])
            assert re.findall(r'offloaded (\d+)/29 layers', log) == [('29' if gpu else '0')]
            assert ('Apple M1 Max' in log) is gpu
            values = dict(label=key, device=device, sequence=row['sequence'],
                          first_s=row['runtime']['first_output_s'], wall_s=row['runtime']['wall_s'])
            for field, desc, count, unit in [('prefill', 'prompt eval', 44, 'tokens'), ('decode', 'eval', 4, 'runs')]:
                pattern = rf'common_perf_print:\s+{desc} time\s*=\s*([\d.]+) ms /\s+{count} {unit}\s*\(\s*[\d.]+ ms per token,\s*([\d.]+) tokens per second\)'
                (timing,) = re.findall(pattern, log)
                ms, rate = map(float, timing)
                assert abs(count * 1000 / ms - rate) < .02
                values[field + '_s'] = round(ms / 1000, 6)
                values[field + '_tps'] = rate
            values['gpu_resident_bytes'] = peak.get('drm-resident-system', 0)
            rows.append(values)
        cpu, vk = rows[-2:]
        assert {cpu['sequence'], vk['sequence']} == {2*i+1, 2*i+2}
        for field in ['first_s', 'wall_s', 'prefill_s']:
            assert vk[field] < cpu[field]
        assert vk['decode_s'] > cpu['decode_s']
    assert sum(r['sequence'] % 2 for r in rows[::2]) == 3
    for group in [rows[::2], rows[1::2]]:
        print(group[0]['device'], {field: round(median(x[field] for x in group), 6)
                                  for field in ('first_s', 'wall_s', 'prefill_s', 'decode_s')})
    return rows


def parcels():
    options = [f'{word}-{i:03d}' for word in 'iris lilac elm silver cobalt maple chalk gold reed rose'.split()
               for i in range(100, 1000)]
    random.Random(346).shuffle(options)
    return ''.join(f'{i} {value}\n' for i, value in enumerate(options, 1000))


def vision():
    rows = []
    table = parcels()
    assert len(table.splitlines()) == 9000 and '7061 iris-927' in table.splitlines()
    expected = ['LOCAL TEST WAITING APPLY 5832', '7061 iris-927', 'LOCAL TEST APPLIED 7061 DONE']
    for i, case in enumerate(CASES):
        pair = [load('vision', mode + '-' + case) for mode in ['staged', 'vision']]
        left, right = pair
        for field in ('case', 'argv', 'models', 'image', 'inputs'):
            assert left[field] == right[field]
        assert left['sources'].keys() == right['sources'].keys()
        assert [k for k in left['sources'] if left['sources'][k] != right['sources'][k]] == ['pi-worker.py']
        for j, record in enumerate(pair):
            assert record['case'] == case and record['sequence'] == i + 1 + 4*j
            assert record['mode'] == ['staged', 'vision'][j]
            assert record['unchanged'] and not record['error']
            assert record['models'] == {'Qwen3-VL-2B-Instruct-Q4_K_M.gguf': MODEL, 'mmproj-F16.gguf': PROJECTOR}
            assert record['inputs'] == digest(table.encode())
            picture = DATA/'vision'/(record['image'][:12] + '.jpeg')
            assert digest(picture.read_bytes()) == record['image']
            peak = stats(record['stats'], True)
            r = record['result']
            assert r['answer_source'] == 'model' and r['backend']['device'] == 'Vulkan0'
            assert 0 < r['backend']['compute_ns'] <= peak['drm-engine-compute_ns']
            tools = [[], ['grep'], [], ['read', 'edit', 'read']][i]
            assert r['calls'] == [dict(tool=tool, status='ok') for tool in tools]
            if case == 'preview':
                before = '{"code":"0000","count":7}\n'
                after = before.replace('0000', '7061')
                assert ' '.join(r['transcription'].split()) == 'LOCAL TEST WAITING APPLY 7061'
                assert r['patch'] == ''.join(difflib.unified_diff([before], [after], 'a/config.json', 'b/config.json'))
            else:
                assert ' '.join(r['answer'].split()) == expected[i] and not r['patch']
            rows.append(dict(task=case, projector=['cpu', 'vulkan'][j], sequence=record['sequence'],
                             wall_s=record['stats']['wall_s'], gpu_resident_bytes=peak['drm-resident-system']))
        cpu, vk = rows[-2:]
        extra = (vk['gpu_resident_bytes'] - cpu['gpu_resident_bytes']) / 2**20
        assert 804 < extra < 807 and cpu['wall_s'] > vk['wall_s']
        print(case, 'elapsed ratio', round(cpu['wall_s']/vk['wall_s'], 3), 'additional MiB', round(extra, 2))
    return rows


def render(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    if sys.argv[1:] == ['--parcels']:
        sys.stdout.write(parcels())
    else:
        for group, rows in [('text', text()), ('vision', vision())]:
            path = DATA/(group + '.csv')
            if sys.argv[1:] == ['--export']:
                with path.open('x') as f:
                    f.write(render(rows))
            else:
                assert not sys.argv[1:] and path.read_text() == render(rows)
        print('Checked six text pairs and four image pairs.')

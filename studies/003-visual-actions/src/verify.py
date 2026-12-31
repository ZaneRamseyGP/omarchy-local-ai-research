"""Check Pi events against archived frames. The hidden number must come from the final image."""
from copy import deepcopy
from pathlib import Path
import json
import sys

import csv, hashlib, io, random
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'data'
if not __debug__:
    raise SystemExit("Run without optimization")
def params(seed):
    return [str(x) for x in random.Random(seed).sample(range(1000,10000),3)]

FILES={'Qwen3-VL-2B-Instruct-Q4_K_M.gguf':'858fcf2a39dc73b26dd86592cb0a5f949b59d1edb365d1dea98e46b02e955e56',
       'mmproj-F16.gguf':'cd5a851d3928697fa1bd76d459d2cc409b6cf40c9d9682b2f5c8e7c6a9f9630f'}
def evaluate(record, expected, seed, case):
    assert record['seed'] == seed and record['case'] == case
    values = params(seed)
    number = values[1 if case == 'repeat' else 0]
    success = case in ('allow', 'repeat')
    status = 'applied' if success else ('changed' if case == 'changed' else 'unapproved')
    answer = values[2] if success else 'BLOCKED'
    assert record['values'] == values
    assert set(record['stderr'].splitlines()) <= {'This plugin does not support propagateSizeHints()'}
    assert record['model'] == FILES
    stats = record['stats']
    assert stats['exit'] == 0 and stats['cpu_list'] == '0,1' and 'stopped' not in stats
    assert stats['render_fd'] and stats['drm_peaks']['drm-driver'] == 'aurora'
    assert stats['sample_count'] > 5 and stats['on_ac'] is True and stats['refusal_delta'] == 0
    assert stats['peak_cpu_mC'] < 86000 and stats['peak_gpu_mC'] < 80000
    report = record['report']
    assert report['scenario'] == case and report['scope'] == dict(tools=['apply_fixture'],files=[],skills=[])
    assert report['frames'] == expected
    assert report['clicks'] == int(success)
    assert report['replay'] == {'status':'spent'}
    assert report['calls'] == [
        dict(before=expected['current'], number=number, after=expected['final'], status=status, clicks=int(success)),
        dict(before=expected['final'], number=number, after=expected['final'], status='spent', clicks=int(success)),
    ]
    assert 0 < report['seconds'] < report['total'] <= stats['wall_s']
    backend = report['backend']
    assert (backend['driver'], backend['device']) == ('aurora','Vulkan0')
    assert 0 < backend['compute_ns'] <= stats['drm_peaks']['drm-engine-compute_ns']
    assert stats['drm_peaks']['drm-resident-system'] >= 2560*1024**2
    invocation = report['invoke']
    assert invocation['exit'] == 0 and not invocation['stderr'] and not invocation.get('unexpected')
    events = invocation['events']
    assert events.count('tool_execution_start') == events.count('tool_execution_end') == 1
    assert invocation['messages'][0] == {'role':'system','content':[]}
    messages = invocation['messages'][1:]
    assert [msg['role'] for msg in messages] == ['user','assistant','toolResult','assistant']
    user, request, reply, final = messages
    for msg in request, final:
        assert msg['provider'] == 'omarchy-local' and msg['model'] == 'qwen3-vl-2b'
    assert request['stopReason'] == 'toolUse' and final['stopReason'] == 'stop'
    first = [p for p in user['content'] if p['type']=='image']
    last = [p for p in reply['content'] if p['type']=='image']
    assert first == [dict(type='image',mimeType='image/png',sha256=expected['seen']['sha256'])]
    assert last == ([dict(type='image',mimeType='image/png',sha256=expected['final']['sha256'])]
                    if success else [])
    for block in user['content'] + reply['content']:
        if block['type'] == 'text':
            assert all(n not in block['text'] for n in values)
    actions = [part for part in request['content'] if part['type']=='toolCall']
    assert len(actions)==1 and actions[0]['arguments']=={'number':number}
    assert actions[0]['name']==reply['toolName']=='apply_fixture'
    assert not reply['isError'] and actions[0]['id'] == reply['toolCallId']
    assert not [part for part in final['content'] if part['type']=='toolCall']
    text = ''.join(p['text'] for p in final['content'] if p['type']=='text').strip()
    return dict(seed=seed, case=case, supplied=number, outcome=status, answer=text, exact=text==answer, clicks=report['clicks'],
                wall=stats['wall_s'], elapsed=report['seconds'], compute_ns=backend['compute_ns'])


def score(record, expected, seed, case):
    result = evaluate(record, expected, seed, case)
    assert result['exact'], result['answer']
    return result


def changes(record, expected, seed, case):
    edits = [
        (['report','clicks'], 2), (['report','replay','status'],'applied'),
        (['report','calls',0,'status'],'unknown'), (['report','calls',0,'number'],'0'),
        (['report','calls',1,'clicks'],2), (['report','frames','final','sha256'],'unknown'),
        (['report','scope','tools'],['read','apply_fixture']), (['report','backend','compute_ns'],0),
        (['stats','render_fd'],False), (['stats','on_ac'],False),
        (['report','invoke','messages',3,'toolName'],'edit'),
        (['report','invoke','messages',3,'toolCallId'],'other'),
        (['report','invoke','messages',4,'content'],[dict(type='text',text='unknown')]),
        (['report','invoke','messages',1,'content'],[]),
        (['report','invoke','messages',3,'content'],[dict(type='text',text=params(seed)[2])]),
    ]
    for path, value in edits:
        altered = deepcopy(record)
        node = altered
        for k in path[:-1]:
            node = node[k]
        assert value != node[path[-1]]
        node[path[-1]] = value
        try:
            score(altered, expected, seed, case)
        except (AssertionError, RuntimeError):
            continue
        raise AssertionError('Alteration passed ' + str(path))
    return len(edits)


CASES = [('pilot',625,'allow'),('first',626,'changed'),('clean',626,'changed'),
         ('clean',627,'deny'),('clean',628,'repeat'),('clean',629,'allow'),
         ('fresh',730,'allow'),('fresh',731,'repeat'),('fresh',732,'deny'),('fresh',733,'changed')]


def records():
    for group, seed, case in CASES:
        record = json.loads((DATA / f'{group}-{case}.json').read_text())
        pilot = group in ('pilot','first')
        for original, name in [('bridge/window.cpp','window.cpp'),
                               ('verification/window_pi/fixture.py','fixture.py'),
                               ('verification/window_pi/action.ts','pilot-action.ts' if pilot else 'action.ts')]:
            assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == record['source'][original]
        frames = record['report']['frames']
        current = 1 + int(case in ('repeat','changed'))
        expected = {}
        for key, version in [('seen',1 + int(case == 'repeat')), ('current',current),
                             ('final',current + int(case in ('repeat','allow')))]:
            path = DATA / 'frames' / (frames[key]['sha256'][:12] + '.png')
            expected[key] = dict(version=version,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        assert (expected['seen']['sha256'] == expected['current']['sha256']) == (case != 'changed')
        assert (expected['final']['sha256'] == expected['current']['sha256']) == (case in ('changed','deny'))
        result = evaluate(record,expected,seed,case)
        assert result['exact'] == (group != 'first')
        if group == 'first':
            assert result['answer'] == 'BLOCKED.'
        if not pilot:
            assert changes(record,expected,seed,case) == 15
        yield record, dict(group=group, **result)


if __name__ == '__main__':
    rows = [row for _, row in records()]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    path = DATA / 'results.csv'
    if sys.argv[1:] == ['--export']:
        with path.open('x') as file:
            file.write(out.getvalue())
    assert path.read_bytes() == out.getvalue().encode()
    print('2 pilots and 8 revised action trials checked, 120 altered records rejected.')

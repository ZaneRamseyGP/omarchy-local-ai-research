"""Reconstruct the original tokenizer-calibrated layouts with just Python."""
import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
LAYOUTS = json.loads((DATA / 'layouts.json').read_text())
RUNTIME = json.loads((DATA / 'runtime.json').read_text())
FIELDS = ['AUDITED dispatch label for ' + k for k in ('ORCHID','CANYON','HARBOR')]


def make(n, seed):
    counts, padding = LAYOUTS[f'{n}-{seed}']
    r=random.Random(seed+n)
    names = 'coral lemon oak ivory copper silver hazel cedar spruce elm olive mango quartz violet maple'.split()
    values = r.sample([f'{c}-{j:03d}' for c in names for j in range(20,990)],3)
    keys = ['ORCHID', 'CANYON', 'HARBOR']
    intro = ('<|im_start|>system\nReport exact fields from the inventory, with no commentary.<|im_end|>\n'
             '<|im_start|>user\nFind the three AUDITED dispatch labels for ORCHID, CANYON, and HARBOR. '
             'Ignore ordinary stock reports. Preserve each word, hyphen and number.\n\n')
    end = ('\nEnd of inventory. What are the three AUDITED dispatch labels for ORCHID, CANYON, and HARBOR? '
           'Reply with just their values in that order, separated by commas.<|im_end|>\n<|im_start|>assistant\n')
    records=[f'\n*** AUDITED dispatch label for {k} = {v} ***\n' for k,v in zip(keys,values)]
    actions=['counted','shipped','displayed','inspected','received','repacked','tested','recycled']
    kinds=['bottles','notebooks','cables','routers','headphones','lanterns','flashlights','cases','servers','tablets']
    entries=[]
    for i in range(n//10):
        entries.append(f'Bin {i+1} in zone {r.choice("ABCD")}: {r.randrange(1,90)} {r.choice(kinds)} {r.choice(actions)}.\n')
    parts = []
    start = 0
    for length in counts:
        parts.append(''.join(entries[start:start+length]))
        start += length
    body = ''.join(p + rec for p, rec in zip(parts, records)) + parts[-1] + ' stock' * padding
    return intro, body, end


def rank(intro, body, end):
    from evidence import search
    query = end.split('End of inventory. ', 1)[1].split('<|im_end|>')[0]
    lines = search(body, query, 8)
    return intro + '\n'.join(row.text for row in lines) + end, [row.line for row in lines]

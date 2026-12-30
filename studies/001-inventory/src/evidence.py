#!/usr/bin/python3 -I
"""Find evidence in UTF-8 text supplied on stdin. No network, subprocess, or file lookup."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
import heapq
import json
import math
import re
import sys

LIMIT = 32 << 20
LINE = 256 << 10

@dataclass(frozen=True)
class Row:
    line: int
    text: str

def lines(document):
    if len(document.encode('utf-8')) > LIMIT or '\0' in document:
        raise ValueError("Expected at most 32 MiB of UTF-8 text without NULs.")
    for number, raw in enumerate(document.split('\n'),1):
        raw=raw.removesuffix('\r')
        if len(raw)>LINE:
            raise ValueError(f"Line {number} exceeds {LINE} characters. Split long lines first.")
        if raw.strip():
            yield Row(number,raw)

def words(text):
    return re.findall(r'[^\W_]+',text.casefold())

def search(document,query,limit=8):
    """Return a bounded lexical ranking in source order, with original line numbers."""
    terms=set(words(query))
    if not 1<=limit<=32 or not terms or len(terms)>128:
        raise ValueError("Use 1 to 128 query terms and 1 to 32 results.")
    frequency=Counter()
    count=total=0
    for row in lines(document):
        tokens=words(row.text)
        count+=1
        total+=len(tokens)
        frequency.update(terms.intersection(tokens))
    if not count or not frequency:
        return []
    avg=total/count
    weights={w:math.log1p((count-f+.5)/(f+.5)) for w,f in frequency.items()}
    def ranked():
        for row in lines(document):
            tokens=words(row.text)
            relevant=Counter(w for w in tokens if w in weights)
            if relevant:
                normalizer=1.2*(.25+.75*len(tokens)/avg)
                score=sum(weights[w]*2.2*f/(f+normalizer) for w,f in relevant.items())
                yield score,-row.line,row
    return sorted((entry[2] for entry in heapq.nlargest(limit,ranked())),key=lambda x:x.line)

def assignments(document,keys):
    """Find all literal, single-line assignments. Repeated values need agreement."""
    if not 1<=len(keys)<=64 or len(set(keys))!=len(keys):
        raise ValueError("Choose 1 to 64 distinct field names.")
    if any(not k or k!=k.strip() or any(c in k for c in '\r\n\0:=') or len(k)>256 for k in keys):
        raise ValueError("Use simple field names without separators.")
    found=defaultdict(list)
    selected=set(keys)
    for row in lines(document):
        t=row.text.strip()
        # Allow a symmetric Markdown emphasis around the whole record.
        for border in ('***','**','__',chr(96)):
            if len(t)>2*len(border) and t.startswith(border) and t.endswith(border):
                t=t[len(border):-len(border)].strip()
                break
        pair=re.split(r'[:=]',t,maxsplit=1)
        if len(pair)!=2:
            continue
        key,value=map(str.strip,pair)
        if key in selected:
            found[key].append((row.line,value))
    result=[]
    for key in keys:
        rows=found[key]
        values={v for _,v in rows}
        if not values or values=={''}:
            state='missing'
        elif len(values)!=1:
            state='ambiguous'
        else:
            state='verified'
        result.append(dict(field=key,state=state,lines=[n for n,_ in rows],
                           value=rows[0][1] if state=='verified' else None))
    return result

def compare(document,keys,answers):
    if len(answers)!=len(keys):
        raise ValueError("Provide exactly one answer per field.")
    records=assignments(document,keys)
    return [dict(r,match=r['state']=='verified' and value==r['value'])
            for value,r in zip(answers,records)]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--find',help='Query for numbered lines from standard input')
    mode.add_argument('--field',action='append',help='Exact field in a name=value or name: value line, repeatable')
    p.add_argument('--limit',type=int,default=8)
    args=p.parse_args()
    try:
        text=sys.stdin.buffer.read(LIMIT+1).decode('utf-8')
        if args.field:
            result=assignments(text,args.field)
            status=0 if all(r['state']=='verified' for r in result) else 1
        else:
            result=[asdict(r) for r in search(text,args.find,args.limit)]
            status=0 if result else 1
        print(json.dumps(result,indent=2))
        return status
    except ValueError as error:
        p.error(str(error))

if __name__=='__main__':
    sys.exit(main())

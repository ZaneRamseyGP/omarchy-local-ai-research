"""Optional replay of recorded proposals in a temporary offscreen Qt window."""
from pathlib import Path
import subprocess
import tempfile

import fixture
from verify import HERE, records, params

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    source = home / 'window.cpp'
    source.write_text(fixture.source((HERE / source.name).read_text()))
    exe = home / 'test-window'
    flags = subprocess.check_output(['pkg-config','--cflags','--libs','Qt6Widgets','Qt6Test'], text=True)
    subprocess.run(['c++','-std=c++20','-fPIC',str(source),'-o',str(exe),*flags.split()], check=True)
    for record, row in records():
        case = row['case']
        report = record['report']
        with fixture.Window(exe, params(row['seed']), home) as window:
            if case == 'repeat':
                assert window.request('replace') == 'changed'
            seen = window.capture()
            if case == 'changed':
                assert window.request('replace') == 'changed'
            current = window.capture()
            grant = fixture.Grant(window, seen, case != 'deny')
            number = report['calls'][0]['number']
            grant.apply(number)
            assert grant.apply(number) == {'status':'spent'}
            assert grant.events == report['calls'], row
            assert window.count() == row['clicks']
            assert report['frames'] == dict(seen=seen.summary(),current=current.summary(),
                                             final=window.capture().summary())
print('All ten offscreen replays matched the archived frames and actions.')

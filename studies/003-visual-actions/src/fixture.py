"""One offscreen Qt button with a second number revealed only after the click."""
from base64 import b64decode
from dataclasses import dataclass
from hashlib import sha256
import re
import subprocess

NUMBER = re.compile(r'[1-9][0-9]{3}')


def source(original):
    # Leave the installed file reader and the original three-frame trial intact.
    additions = [
        ('  int generation = 0, clicks = 0;',
         '''  if (argc != 4) return 2;
  const QString first(argv[1]), replacement(argv[2]), receipt(argv[3]);
  if (first == replacement || first == receipt || replacement == receipt) return 2;
  int generation = 0, clicks = 0;'''),
        ('QString::number(QRandomGenerator::global()->bounded(1000,10000))',
         'generation == 1 ? first : replacement'),
        ('state.setText("APPLIED " + code);','state.setText("RECEIPT " + receipt);'),
        ('if (line == "capture") {','''if (line == "count") {
      output << "clicks " << clicks << Qt::endl;
    } else if (line == "capture") {'''),
    ]
    for before, after in additions:
        if original.count(before) != 1:
            raise ValueError("The original Qt fixture changed.")
        original = original.replace(before, after)
    return original


@dataclass(frozen=True)
class Frame:
    generation: int
    image: str

    @property
    def fingerprint(self):
        return sha256(b64decode(self.image, validate=True)).hexdigest()

    def summary(self):
        return {'version': self.generation, 'sha256': self.fingerprint}


class Window:
    def __init__(self, exe, values, home):
        if (len(values) != 3 or len(set(values)) != 3 or
                not all(NUMBER.fullmatch(v) for v in values)):
            raise ValueError('Expected three distinct four-digit numbers.')
        self.command = [str(exe), *values]
        self.folder = str(home)

    def __enter__(self):
        env = dict(HOME=self.folder, PATH='/usr/bin', LANG='C.UTF-8',
                   XDG_RUNTIME_DIR=self.folder, QT_QPA_PLATFORM='offscreen',
                   QT_QUICK_BACKEND='software', QT_OPENGL='software')
        self.process = subprocess.Popen(self.command, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True)
        return self

    def __exit__(self, *args):
        try:
            self.process.communicate('quit\n', timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
            raise
        if self.process.returncode and not args[0]:
            raise RuntimeError('Qt did not exit normally')

    def request(self, command):
        if '\n' in command or '\r' in command:
            raise ValueError('Only one command at a time')
        self.process.stdin.write(command + '\n')
        self.process.stdin.flush()
        result = self.process.stdout.readline(128 * 1024)
        if not result.endswith('\n'):
            raise RuntimeError('Incomplete Qt response')
        return result.rstrip('\n')

    def capture(self):
        generation, data = self.request('capture').split()
        png = b64decode(data, validate=True)
        if (not png.startswith(b'\x89PNG\r\n\x1a\n') or
                int.from_bytes(png[16:20]) != 540 or int.from_bytes(png[20:24]) != 270):
            raise ValueError('Unexpected Qt image')
        return Frame(int(generation), data)

    def count(self):
        return int(self.request('count').removeprefix('clicks '))


class Grant:
    """One pre-authorized action in one exact state of this test process."""
    def __init__(self, window, frame, approved):
        self.window = window
        self.frame = frame
        self.approved = approved is True
        self.used = False
        self.events = []

    def apply(self, number):
        current = self.window.capture()
        result = {'before': current.summary(), 'number': number}
        self.events.append(result)
        if self.used:
            reason = 'spent'
        elif not self.approved:
            reason = 'unapproved'
        elif not isinstance(number, str) or not NUMBER.fullmatch(number):
            reason = 'invalid'
        elif current != self.frame:
            reason = 'changed'
        else:
            self.used = True
            reply = self.window.request(f'approve {current.generation} {number}')
            reason = 'applied' if reply == 'accepted 1' else 'mismatch'
        # A refused attempt also ends this grant.
        self.used = True
        after = self.window.capture()
        result.update(after=after.summary(), status=reason, clicks=self.window.count())
        if reason == 'applied':
            if after.generation != current.generation + 1 or current.image == after.image:
                raise RuntimeError('Expected a visible change.')
            return {'status': reason, 'image': after.image}
        if after != current:
            raise RuntimeError('Refused action changed the window.')
        return {'status': reason}

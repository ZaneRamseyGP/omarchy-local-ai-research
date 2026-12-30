"""Launch Pi on explicit copies in a private, offline workspace."""
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import unicodedata


HERE = Path(__file__).resolve().parent / "local-agent"
SKILLS = Path("/usr/share/omarchy/default/agents/skills")
FILE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,99}")
SKILL = re.compile(r"omarchy(?:-[a-z0-9]+)*")
LIMIT = 24 * 1024
SEARCH_LIMIT = 4 * 1024 * 1024


def request(task, paths, skills, suggest=None, search=()):
    if not task.strip() or len(task.encode()) > 4096 or "\0" in task:
        raise ValueError("Provide a short question after --pi.")
    if not paths and not skills and not suggest and not search:
        raise ValueError("Give Pi --file, --search, --suggest FILE or --skill omarchy.")
    files = {}
    remaining = {False: LIMIT, True: SEARCH_LIMIT}
    for path in [*paths, *search, *([suggest] if suggest else [])]:
        searchable = path in search
        limit = remaining[searchable]
        if not FILE.fullmatch(path.name) or path.name in files:
            raise ValueError("Use unique, simple filenames without a leading dot.")
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                raise ValueError("Use up to 24 KiB of text for reading and editing, or 4 MiB for --search.")
            data = f.read(limit + 1)
        if len(data) > limit or b"\0" in data:
            raise ValueError("Choose UTF-8 text files within the selected size limit.")
        files[path.name] = data.decode("utf-8")
        remaining[searchable] -= len(data)
    for name in skills:
        file = SKILLS / name / "SKILL.md"
        if not SKILL.fullmatch(name) or not file.is_file() or file.resolve() != file:
            raise ValueError("Choose an installed Omarchy skill, for example --skill omarchy.")
    return dict(task=task, files=files, skills=sorted(set(skills)),
                suggest=suggest.name if suggest else None, search=[p.name for p in search])


def command(binary, model):
    for p in (binary / "llama-server", model, Path("/usr/bin/bwrap"), Path("/usr/bin/pi"),
              Path("/usr/share/omarchy-local-ai/agent_local.py")):
        if not p.is_file():
            raise ValueError(f"Required file is unavailable: {p}")
    return [
        "/usr/bin/bwrap", "--die-with-parent", "--unshare-all", "--new-session",
        "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/bin", "/bin", "--symlink", "usr/bin", "/sbin",
        "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/run", "--tmpfs", "/tmp",
        "--dir", "/sys", "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache",
        "--ro-bind", str(binary), "/llama", "--ro-bind", str(model), "/model.gguf",
        "--ro-bind", str(HERE / "pi-worker.py"), "/worker.py",
        "--ro-bind", str(HERE / "pi-scope.ts"), "/pi-scope.ts",
        "--clearenv", "--setenv", "HOME", "/tmp/home", "--setenv", "PATH", "/usr/bin",
        "--setenv", "LANG", "C.UTF-8", "--setenv", "PI_OFFLINE", "1",
        "--setenv", "PI_SKIP_VERSION_CHECK", "1", "--setenv", "XDG_RUNTIME_DIR", "/tmp/runtime",
        "--chdir", "/tmp", "/usr/bin/python3", "-IB", "/worker.py",
    ]


def launch(data, binary, model):
    available = next(int(s.split()[1]) for s in Path("/proc/meminfo").read_text().splitlines()
                     if s.startswith("MemAvailable:"))
    if available < 5 * 1024 * 1024:
        raise ValueError("Free at least 5 GiB of memory for the local model and desktop.")
    with subprocess.Popen(command(binary, model), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, env={"PATH": "/usr/bin", "LANG": "C.UTF-8"}) as process:
        try:
            out, _ = process.communicate(json.dumps(data).encode(), timeout=370)
        except BaseException:
            process.kill()
            process.wait()
            raise
        if not out:
            raise ValueError("Pi could not open a private workspace. Check bubblewrap support.")
        result = json.loads(out)
        if process.returncode or "error" in result:
            raise ValueError("Local Pi stopped. " + result.get("error", "No complete reply."))
    return result


def printable(text):
    return "".join(c if c in "\n\t" or not unicodedata.category(c).startswith("C")
                   else ascii(c)[1:-1] for c in text)


def run(opts, binary, model):
    data = request(" ".join(opts.question), opts.file, opts.skill, opts.suggest, opts.search)
    try:
        result = launch(data, binary, model)
    except KeyboardInterrupt:
        print("Local Pi cancelled. Originals are unchanged.", file=sys.stderr)
        return 130
    if opts.json:
        print(json.dumps(result))
        return 0
    calls = ", ".join(c["tool"] + " " + c["status"] +
                      (" (" + c["reason"] + ")" if c.get("reason") else "") for c in result["calls"])
    print("Local Pi · " + (printable(calls) or "No tools used"), file=sys.stderr)
    print(printable(result["answer"]))
    if opts.suggest:
        if result["patch"]:
            print("\nProposed changes · originals unchanged")
            print(printable(result["patch"]), end="")
        else:
            print("No changes proposed. Originals are unchanged.", file=sys.stderr)
    return 0

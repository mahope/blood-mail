# Tries in Windows that messages in HTML are placed by a process of their own, and that the window lives on when that one does not. For a machine that
# is thrown away. Every line that begins with RED is a mistake, and then it ends with 1.
#     python -I -X utf8 try-apart.py FOLDER ARCHIVE
import os, pathlib, struct, subprocess, sys, tarfile, time

TOP, NEW = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).resolve()
red = 0


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what}{'' if well else ': ' + str(more)[-1500:]}", flush=True)
    red += not well


def ours():
    """The number and the parent of each of ours."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='mail-app.exe'\" | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) $($_.CommandLine -match 'place-messages')\" }"], capture_output=True, text=True).stdout
    return [(int(a), int(b), c == "True") for a, b, c in (l.split() for l in out.splitlines() if l.strip())]


def text(s): return struct.pack("<Q", len(s.encode())) + s.encode()


def job(version, number, html):
    b = text(version) + struct.pack("<QQ", number, 1) + text(html) + b"\1" + struct.pack("<f", 600.0) + b"\0" + struct.pack("<QQ", 0, 0)
    return struct.pack("<Q", len(b)) + b


def answer(p):
    n = struct.unpack("<Q", p.stdout.read(8))[0]
    return p.stdout.read(n)


TOP.mkdir(parents=True)
with tarfile.open(NEW) as t: t.extractall(TOP / "program", filter="data")
app, mail, store = TOP / "program" / "mail-app.exe", TOP / "program" / "mail.exe", TOP / "home" / "mail.db"
env = {**os.environ, "LOCALAPPDATA": str(TOP / "local"), "APPDATA": str(TOP / "roam")}
for f in "home", "local", "roam", "eml": (TOP / f).mkdir()
version = subprocess.run([str(mail), "version"], capture_output=True, text=True).stdout.split()
version = next(w for w in version if w[0].isdigit())

p = subprocess.Popen([str(app), "--place-messages"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
for n in 5, 6:
    began = time.monotonic()
    p.stdin.write(job(version, n, "<div><p>Hello</p></div>"))
    p.stdin.flush()
    a = answer(p)
    ok(f"the process answers about message {n}", struct.unpack("<Q", a[:8])[0] == n and b"Hello" in a, a[:200])
    print(f"      {(time.monotonic() - began) * 1000:.0f} ms", flush=True)
p.stdin.close()
ok("it ends when nobody asks any more", p.wait(5) == 0, p.returncode)

(TOP / "eml" / "1.eml").write_bytes(b"From: Ann <ann@example.test>\r\nTo: Me <me@example.test>\r\nSubject: Spring\r\nDate: Mon, 28 Dec 2026 10:00:00 +0000\r\nMessage-ID: <n1@example.test>\r\nMIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<body style='background:#eee'><table width=600><tr><td>One</td><td style='color:red'>Two</td></tr></table></body>\r\n")
r = subprocess.run([str(mail), "--store", str(store), "import", "--account", "home", "--address", "me@example.test", str(TOP / "eml")], capture_output=True, text=True, env=env)
ok("a message is brought in", r.returncode == 0, r.stdout + r.stderr)
mark = pathlib.Path(str(store) + ".drawing")

for how in "as it is", "its process is ended all the time", "the window is ended by force":
    w = subprocess.Popen([str(app), str(store)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**env, "MAIL_PLAY": "open"})
    ended, kids = 0, set()
    for _ in range(25):
        for pid, parent, places in ours():
            if places and parent == w.pid:
                kids.add(pid)
                if how.startswith("its"): ended += subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True).returncode == 0
        if w.poll() is not None: break
        time.sleep(0.4)
    ok(f"{how}: a process of its own was there", len(kids) >= 1, ours())
    ok(f"{how}: the window lives on", w.poll() is None, w.returncode)
    if how.startswith("its"): ok(f"{how}: it was ended", ended > 0)
    if how == "as it is": ok(f"{how}: there is one, and it is used again", len(kids) == 1, kids)
    ok(f"{how}: nothing is left in the file of what is being drawn", not mark.exists(), mark.read_bytes() if mark.exists() else "")
    began = time.monotonic()
    subprocess.run(["taskkill", *(["/F"] if "force" in how else []), "/PID", str(w.pid)], capture_output=True)
    while ours() and time.monotonic() - began < 15: time.sleep(0.2)
    ok(f"{how}: both have gone, in {time.monotonic() - began:.1f} s", not ours(), ours())
sys.exit(1 if red else 0)

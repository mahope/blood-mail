# Tries in Windows, in a real window with invented mail, what happens when a message wants too much. For a machine that is thrown away. Each program
# is the same source with one line changed, so that it goes wrong on purpose. Every line that begins with RED is a mistake, and then it ends with 1.
#     python -I -X utf8 try-limits.py FOLDER
# FOLDER has mail.exe, low.exe (3 lines: little memory, and it stops at a picture 41 wide), stuck.exe (starts no process, and never comes back from
# a message with a certain word) and waits.exe (the same, and it waits for that when it closes).
import base64, os, pathlib, struct, subprocess, sys, time, zlib

TOP = pathlib.Path(sys.argv[1]).resolve()
env = {**os.environ, "LOCALAPPDATA": str(TOP / "local"), "APPDATA": str(TOP / "roam"), "MAIL_LOOK": "light"}
for f in "local", "roam", "shots": (TOP / f).mkdir(exist_ok=True)
red = 0


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what}{'' if well else ': ' + str(more)[-800:]}", flush=True)
    red += not well


def png(w, h):
    row = b"\0" + bytes((40, 120, 200)) * w
    part = lambda kind, b: struct.pack(">I", len(b)) + kind + b + struct.pack(">I", zlib.crc32(kind + b))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(row * h, 9)) + part(b"IEND", b"")


def mail(n, subject, html, picture=None, thread=False, wide=300):
    head = f"From: Ann <ann@example.test>\r\nTo: Me <me@example.test>\r\nSubject: {subject}\r\nDate: Mon, 28 Dec 2026 10:{n:02}:00 +0000\r\nMessage-ID: <n{n}@example.test>\r\nMIME-Version: 1.0\r\n"
    if thread and n: head += "In-Reply-To: <n0@example.test>\r\nReferences: <n0@example.test>\r\n"
    if picture is None: return (head + f"Content-Type: text/html; charset=utf-8\r\n\r\n{html}\r\n").encode()
    coded = base64.encodebytes(picture).decode().replace("\n", "\r\n")
    return (head + f"Content-Type: multipart/related; boundary=x\r\n\r\n--x\r\nContent-Type: text/html; charset=utf-8\r\n\r\n{html}<img src='cid:p@example.test' width={wide}>\r\n--x\r\nContent-Type: image/png\r\nContent-ID: <p@example.test>\r\nContent-Transfer-Encoding: base64\r\n\r\n{coded}--x--\r\n").encode()


def store(name, mails, seen=False):
    home = TOP / name
    (home / "eml").mkdir(parents=True)
    for i, m in enumerate(mails): (home / "eml" / f"{i:02}.eml").write_bytes(m)
    r = subprocess.run([str(TOP / "mail.exe"), "--store", str(home / "mail.db"), "import", "--account", "home", "--address", "me@example.test", *(["--unread"] if not seen else []), str(home / "eml")], capture_output=True, text=True, env=env)
    if r.returncode: r = subprocess.run([str(TOP / "mail.exe"), "--store", str(home / "mail.db"), "import", "--account", "home", "--address", "me@example.test", str(home / "eml")], capture_output=True, text=True, env=env)
    ok(f"{name}: the messages are brought in", r.returncode == 0, r.stdout + r.stderr)
    return home / "mail.db"


def kids(app, parent):
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"Get-CimInstance Win32_Process -Filter \"Name='{app}.exe'\" | ForEach-Object {{ \"$($_.ProcessId) $($_.ParentProcessId)\" }}"], capture_output=True, text=True).stdout
    return [int(l.split()[0]) for l in out.splitlines() if l.strip() and int(l.split()[1]) == parent]


def shot(name):
    p = TOP / "shots" / f"{name}.png"
    subprocess.run(["powershell", "-NoProfile", "-Command", f"Add-Type -AssemblyName System.Windows.Forms,System.Drawing; $b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; $i=New-Object System.Drawing.Bitmap $b.Width,$b.Height; $g=[System.Drawing.Graphics]::FromImage($i); $g.CopyFromScreen(0,0,0,0,$i.Size); $i.Save('{p}')"], capture_output=True)


def run(app, db, plays, name, seconds=10):
    """Opens the window, does this, and says how it is after a while: the program, and all processes it has started."""
    w = subprocess.Popen([str(TOP / f"{app}.exe"), str(db)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**env, "MAIL_PLAY": plays})
    all_kids, end = set(), time.monotonic() + seconds
    while time.monotonic() < end and w.poll() is None:
        all_kids |= set(kids(app, w.pid))
        time.sleep(0.2)
    shot(name)
    return w, all_kids


def close(w, most=30):
    began = time.monotonic()
    subprocess.run(["taskkill", "/PID", str(w.pid)], capture_output=True)
    try: w.wait(most)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(w.pid)], capture_output=True)
        return None
    return time.monotonic() - began


mark = lambda db: (pathlib.Path(str(db) + ".drawing").read_text().split() if pathlib.Path(str(db) + ".drawing").exists() else [])
small = "<body style='background:#eee'><table width=600><tr><td>One</td><td style='color:red'>Two</td></tr></table></body>"
large = "<table width=600>" + "<tr><td style='color:#112233;padding:4px;border:1px solid #445566'><b>Some</b> words <i>here</i></td></tr>" * 1500 + "</table>"

# Too much memory.
db = store("memory", [mail(1, "Small", small), mail(2, "Large", large)])
w, k = run("low", db, "open", "memory-large")
ok("memory: the process for the large one has ended", not kids("low", w.pid), k)
ok("memory: the window lives on", w.poll() is None, w.returncode)
ok("memory: the message is not waited for any more", mark(db) == [], mark(db))
ok("memory: it closes at once", (t := close(w)) is not None and t < 5, t)
w, k = run("low", db, "open back down open", "memory-small")
ok("memory: the small one after it has a new process, that lives on", w.poll() is None and len(kids("low", w.pid)) == 1, k)
close(w)

# A picture that stops the program.
db = store("picture", [mail(1, "Picture", small, png(41, 30))])
w, _ = run("low", db, "open", "picture-1")
ok("picture: it stops the program the first time", w.poll() not in (None, 0), w.returncode)
number = mark(db)
ok("picture: the number of the message is in the file", len(number) == 1, number)
for n in 2, 3:
    w, _ = run("low", db, "open", f"picture-{n}")
    ok(f"picture: start {n} shows the message, and the window lives on", w.poll() is None, w.returncode)
    ok(f"picture: it is still in the file after start {n}", close(w) is not None and mark(db) == number, mark(db))
w, _ = run("low", db, "open html", "picture-4")
ok("picture: it stops again only when the owner asks for the HTML", w.poll() not in (None, 0), w.returncode)
w, _ = run("low", db, "open", "picture-5")
ok("picture: and is text again after that", w.poll() is None, w.returncode)
close(w)

# Nothing can be started, and the program never comes back from placing the message itself.
for app, most in ("stuck", 12), ("waits", None):
    db = store(app, [mail(1, "Stuck", "<p>forever and ever</p>")])
    w, k = run(app, db, "open", f"{app}-1", 6)
    ok(f"{app}: no process was started, and the window lives on", w.poll() is None and not k, (w.returncode, k))
    t = close(w)
    if most is None:
        ok(f"{app}: without the limit it is still there after 30 s, so this trial can fail", t is None, t)
        break
    ok(f"{app}: it has closed after {t or 0:.1f} s, and well", t is not None and t < most and w.returncode == 0, (t, w.returncode))
    ok(f"{app}: the message is in the file", len(mark(db)) == 1, mark(db))
    w, _ = run(app, db, "open", f"{app}-2", 6)
    ok(f"{app}: the next time it is text, and the window closes at once", w.poll() is None and (t := close(w)) is not None and t < 4, t)

# Ten messages with large pictures.
db = store("ten", [mail(n, "Ten", f"<p>Number {n}</p>", png(1360, 4000), True) for n in range(10)])
w, _ = run("low", db, "open end", "ten-end", 25)
ok("ten: the window lives on", w.poll() is None, w.returncode)
r = subprocess.run(["powershell", "-NoProfile", "-Command", f"$p=Get-Process -Id {w.pid}; \"$([int]($p.PrivateMemorySize64/1MB)) MB now, $([int]($p.PeakPagedMemorySize64/1MB)) MB at most\""], capture_output=True, text=True)
print("      ten:", r.stdout.strip(), flush=True)
ok("ten: it closes at once", (t := close(w)) is not None and t < 5, t)
db = store("line", [mail(n, "Line", f"<p>Number {n}</p>", png(1360, 4000), True, 60) for n in range(10)])
w, _ = run("low", db, "open end", "line-end", 20)
ok("line: the window lives on", w.poll() is None, w.returncode)
close(w)
sys.exit(1 if red else 0)

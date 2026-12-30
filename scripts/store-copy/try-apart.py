# Tries in Windows that messages in HTML are placed by a process of their own, and that the window lives on when that one does not. For a machine that
# is thrown away. Every line that begins with RED is a mistake, and then it ends with 1.
#     python -I -X utf8 try-apart.py FOLDER ARCHIVE [worst|heavy]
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


def job(version, number, html, known={}):
    b = text(version) + struct.pack("<QQ", number, 1) + text(html) + b"\1" + struct.pack("<f", 600.0) + b"\0" + struct.pack("<QQ", 0, len(known)) + b"".join(text(k) + struct.pack("<f", x) for k, x in known.items())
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

SHORT = [True]


def key(word, size, *on):
    """As the window calls a word in one look. Whether a whole size ends with .0 there is found out with the smallest mail."""
    n = next(x for x in (f"{size:.{d}g}" for d in range(1, 10)) if "e" not in x and struct.pack("<f", float(x)) == struct.pack("<f", size))
    if "." not in n and not SHORT[0]: n += ".0"
    return " ".join([n, *("true" if x else "false" for x in on), word])


def worst():
    """How much memory the process takes at most, and how long, for the largest mails that are let through. As `safe.clean` writes them."""
    import ctypes, threading
    from ctypes import wintypes as w

    class Counters(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [(n, ctypes.c_size_t) for n in ("peak_set", "set", "pp", "p", "pn", "n", "page", "peak_page")]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.K32GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]

    def memory(p):
        c = Counters()
        c.cb = ctypes.sizeof(c)
        if not k.K32GetProcessMemoryInfo(int(p._handle), ctypes.byref(c), c.cb): return 0, 0
        return c.peak_page / 1e6, c.peak_set / 1e6

    def page(body, css=""): return (f"<style>\n{css}</style>" if css else "") + f'<div class="safe-mail" style="overflow:auto">{body}</div>'

    MOST = 1_990_000
    def fill(one, start="", end="", css="", elements=19_900, each=1):
        room = MOST - len(page(start + end, css).encode())
        return page(start + one * min(room // len(one.encode()), elements // each) + end, css)

    many = "".join(f" x-c{n}" for n in range(40)).strip()
    rules = "".join(f".safe-mail .x-c{n % 40} .x-c{(n * 7) % 40}{{color:#{n % 4096:03x};margin:0 {n % 5}px;padding:{n % 3}px}}\n" for n in range(4999))
    slow = "".join(f".safe-mail{' .x-c0' * (n % 9 + 1)}{{color:#{n % 4096:03x}}}\n" for n in reversed(range(4999)))
    deep = 95 // 3
    grid = "<tr>" + "<td>one word</td>" * 9 + "</tr>"
    style100 = ";".join(f"padding-left:{n}px" for n in range(99))
    mails = {
        "small": page("<p>Hello</p>"),
        "2 MB of words": fill("word and more ", "<p>", "</p>"),
        "words of a different kind each": page("<p>" + " ".join(f"w{n:x}" for n in range(300_000))[:MOST - 100] + "</p>"),
        "one word of 2 MB": page("<p>" + "x" * MOST + "</p>"),
        "long words": page("<p>" + " ".join(f"{n:x}" + "y" * 200 for n in range(9500))[:MOST - 100] + "</p>"),
        "20,000 paragraphs": fill("<p>Some words that are read</p>"),
        "20,000 small elements": fill("<b>x</b>"),
        "11,000 grounds": page('<div style="background-color:red;height:2px;border:1px solid blue">a</div>' * 2300),
        "5,000 rules on all": fill(f'<p class="{many}"><b class="{many}">a</b></p>', css=rules, each=2),
        "5,000 long selectors in the worst order": fill('<div class="x-c0"><b class="x-c0">a</b></div>', '<div class="x-c0">' * 80, "</div>" * 80, slow, each=2),
        "tables in tables, 31 deep": page('<table width="100%"><tr><td>' * deep + "x" + "</td></tr></table>" * deep),
        "tables in tables, three of each": page(("<table><tr>" + "<td>") * 10 + (f"<table>{grid * 6}</table>") * 60 + "</td></tr></table>" * 10),
        "one table of 4,000 cells": page(f"<table>{grid * 440}</table>"),
        "a table of 60 columns that share": page("<table>" + ("<tr>" + '<td colspan="7">word</td>' * 8 + "</tr>") * 480 + "</table>"),
        "tables that leave out the end": fill("<table><tr><td>a b c</td></tr></table>", each=3, elements=11_900),
        "9,900 boxes at the side": fill('<b style="float:left;width:0"></b><wbr>', each=2),
        "39 boxes at the side with much after": page(('<b style="float:left;width:0">a</b>' + "<i>word word</i>" * 400) * 39),
        "boxes at the side and what ends them": fill('<div style="float:left;width:30%">word word</div><p style="clear:both">word</p>', each=2),
        "flex in flex": page('<div style="display:flex;flex-wrap:wrap;gap:4px">' * 90 + "<div>one two</div>" * 5000 + "</div>" * 90),
        "100 declarations on each": fill(f'<p style="{style100}">a</p>'),
        "19,000 large pictures": fill('<img src="cid:a@example.com" width="9999" height="9999">'),
        "19,000 pictures, each another": page("".join(f'<img src="cid:{n}@example.com" width="4000" height="4000" alt="A b">' for n in range(19_000))),
        "2,000 links": page("".join(f'<a href="https://example.com/{n}">a link</a> ' for n in range(1990))),
        "120 elements in each other": page("<div>" * 95 + "word " * 380_000 + "</div>" * 95),
    }
    results = []
    for name, html in mails.items():
        if len(html.encode()) > 2_000_000: ok(f"{name}: small enough to be asked for", False, len(html.encode()))
        p = subprocess.Popen([str(app), "--place-messages"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        known, times, what, size = {}, [], "", 0
        # The window measures the words, and has it placed again. It does that three times at most.
        for turn in range(4):
            box, began = [], time.monotonic()
            def run(p=p, box=box, known=known):
                try:
                    p.stdin.write(job(version, 5, html, known))
                    p.stdin.flush()
                    box.append(answer(p))
                except (OSError, struct.error): box.append(None)
            t = threading.Thread(target=run, daemon=True)
            t.start()
            t.join(60)
            times.append(time.monotonic() - began)
            a = box[0] if box else b""
            what = "no answer in 60 s" if not box else f"it stopped with {p.wait(10)}" if a is None else "placed" if placed(a)[0] else "as text"
            size = max(size, len(a or b""))
            new = placed(a)[1] if a else {}
            if turn == 1 and name == "small" and new: SHORT[0] = False
            if what != "placed" or not new: break
            known.update(new)
        page_, set_ = memory(p)
        results.append((page_, set_, max(times), name, what))
        print(f"      {name}: {len(html) / 1e6:.2f} MB, {what}, {' + '.join(f'{x:.2f}' for x in times)} s, at most {page_:.0f} MB asked for and {set_:.0f} MB in use, answer {size / 1e6:.2f} MB", flush=True)
        p.kill()
        p.wait()
    for n, unit in (0, "MB asked for"), (1, "MB in use"), (2, "s"):
        most = max(results, key=lambda r: r[n])
        print(f"      the most: {most[n]:.1f} {unit}, {most[3]}", flush=True)
    ok("none stopped the process", not [r for r in results if r[4].startswith("it stopped")], [r[3:] for r in results if r[4].startswith("it stopped")])
    print(f"      longer than 8 s: {[r[3] for r in results if r[2] > 8]}", flush=True)


def placed(a):
    """Whether there is a card in the answer, and the words that are to be measured with their widths."""
    n, at, new = struct.unpack("<Q", a[16:24])[0], 24, {}
    for _ in range(n):
        long = struct.unpack("<Q", a[at:at + 8])[0]
        word, face = a[at + 8:at + 8 + long].decode(), a[at + 8 + long:at + 15 + long]
        size = struct.unpack("<f", face[:4])[0]
        new[key(word, size, *face[4:7])] = len(word) * size * 0.5
        at += 15 + long
    return a[at] == 1, new


def heavy():
    """How much memory the window and the process that places take, with one picture in 500 rules for 1,000 paragraphs, and with a small mail."""
    import base64, ctypes, threading
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = k.OpenProcess.restype = k.CreateToolhelp32Snapshot.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.CloseHandle.argtypes = [w.HANDLE]
    k.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    k.K32GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]
    size_t = ctypes.c_size_t

    class Counters(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [(n, size_t) for n in ("peak_set", "set", "pp", "p", "pn", "n", "page", "peak_page")]

    class Entry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", size_t), ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("base", ctypes.c_long), ("flags", w.DWORD), ("name", w.WCHAR * 260)]

    class Limits(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("least", size_t), ("most", size_t), ("active", w.DWORD), ("affinity", size_t), ("priority", w.DWORD), ("schedule", w.DWORD), ("io", ctypes.c_uint64 * 6), ("process", size_t), ("job", size_t), ("peak_process", size_t), ("peak_job", size_t)]

    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]

    def limited(p):
        """No process of it gets more than 4 GB, or the machine would stop."""
        job = k.CreateJobObjectW(None, None)
        most = Limits(flags=0x100, process=4 << 30)
        ok("there is a limit", k.SetInformationJobObject(job, 9, ctypes.byref(most), ctypes.sizeof(most)) and k.AssignProcessToJobObject(job, int(p._handle)), ctypes.get_last_error())

    def kids(parent):
        snap, e, out = k.CreateToolhelp32Snapshot(2, 0), Entry(size=ctypes.sizeof(Entry)), []
        more = k.Process32FirstW(snap, ctypes.byref(e))
        while more:
            if e.parent == parent and e.name == "mail-app.exe": out.append(e.pid)
            more = k.Process32NextW(snap, ctypes.byref(e))
        k.CloseHandle(snap)
        return out

    def peak(handle):
        c = Counters(cb=ctypes.sizeof(Counters))
        return (c.peak_page / 1e6, c.peak_set / 1e6) if k.K32GetProcessMemoryInfo(handle, ctypes.byref(c), c.cb) else (0, 0)

    data = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + bytes(1_425_000)).decode()
    mails = {"a small mail": "<p>Hello</p>", "the heavy mail": "<style>" + ",".join(["p"] * 500) + "{background-image:url(" + data + ")}</style>" + "<p>x</p>" * 1000}
    found = {}
    for n, (name, html) in enumerate(mails.items()):
        folder, store = TOP / f"eml{n}", TOP / "home" / f"heavy{n}.db"
        folder.mkdir()
        (folder / "1.eml").write_bytes(b"From: Ann <ann@example.test>\r\nTo: Me <me@example.test>\r\nSubject: Spring\r\nDate: Mon, 28 Dec 2026 10:00:00 +0000\r\nMessage-ID: <n1@example.test>\r\nMIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n" + base64.encodebytes(html.encode()).replace(b"\n", b"\r\n"))
        r = subprocess.run([str(mail), "--store", str(store), "import", "--account", "home", "--address", "me@example.test", str(folder)], capture_output=True, text=True, env=env)
        ok(f"{name}: it is brought in, {len(html) / 1e6:.2f} MB", r.returncode == 0, r.stdout + r.stderr)
        p = subprocess.Popen([str(app), str(store)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**env, "MAIL_PLAY": "open"})
        limited(p)
        handles, most, began, free = {}, {}, time.monotonic(), None
        while time.monotonic() - began < 30 and p.poll() is None:
            for pid in kids(p.pid):
                if pid not in handles: handles[pid] = k.OpenProcess(0x1000, False, pid)
            for pid, h in handles.items(): most[pid] = max(most.get(pid, (0, 0)), peak(h))
            most["window"] = max(most.get("window", (0, 0)), peak(int(p._handle)))
            time.sleep(0.02)
        ok(f"{name}: the window lives on", p.poll() is None, p.returncode)
        ok(f"{name}: it was placed by a process of its own", len(handles) > 0)
        a, b = most["window"], max((v for x, v in most.items() if x != "window"), default=(0, 0))
        found[name] = a, b
        print(f"      {name}: the window at most {a[0]:.0f} MB asked for and {a[1]:.0f} MB in use; the {len(handles)} that placed at most {b[0]:.0f} and {b[1]:.0f} MB", flush=True)
        subprocess.run(["taskkill", "/F", "/PID", str(p.pid)], capture_output=True)
        p.wait()
        while ours(): time.sleep(0.5)
    (sa, sb), (ha, hb) = found["a small mail"], found["the heavy mail"]
    print(f"      the heavy mail takes {ha[0] - sa[0]:.0f} MB more in the window and {hb[0] - sb[0]:.0f} MB more in the process that places", flush=True)
    clean = "<style>\n" + ",".join([".safe-mail p"] * 500) + "{background-image:url('" + data + "')}\n</style>" + '<div class="safe-mail" style="overflow:auto">' + "<p>x</p>" * 1000 + "</div>"
    p = subprocess.Popen([str(app), "--place-messages"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    limited(p)
    box, began, h = [], time.monotonic(), int(p._handle)
    def run():
        try:
            p.stdin.write(job(version, 5, clean))
            p.stdin.flush()
            box.append(answer(p))
        except (OSError, struct.error): box.append(None)
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(60)
    took, m = time.monotonic() - began, peak(h)
    a = box[0] if box else b""
    print(f"      asked directly: {len(clean) / 1e6:.2f} MB, {'no answer in 60 s' if not box else 'it stopped' if a is None else 'placed' if placed(a)[0] else 'as text'}, {took:.2f} s, at most {m[0]:.0f} MB asked for and {m[1]:.0f} MB in use", flush=True)
    p.kill()


if sys.argv[3:] == ["heavy"]:
    heavy()
    sys.exit(1 if red else 0)

if sys.argv[3:] == ["worst"]:
    worst()
    sys.exit(1 if red else 0)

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

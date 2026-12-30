# Tries messages in HTML in a real window on Windows, with invented mail: how they look, the wheel, a click on a link, marking words, and what happens
# when what draws them stops, or a message is made to take for ever. For a machine that is thrown away.
#     python -I -X utf8 window.py FOLDER PAGES
# FOLDER has mail.exe and mail-app.exe. Each line that begins with RED is a mistake, and then it ends with 1. The pictures are in FOLDER/shots.
import base64, ctypes, io, os, pathlib, struct, subprocess, sys, time, zlib
from ctypes import wintypes
from PIL import Image, ImageChops, ImageGrab

TOP, PAGES = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
env = {**os.environ, "LOCALAPPDATA": str(TOP / "local"), "APPDATA": str(TOP / "roam"), "MAIL_LOOK": "light"}
for f in "local", "roam", "shots": (TOP / f).mkdir(exist_ok=True)
user = ctypes.WinDLL("user32")
user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
red = 0


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what}{'' if well else ': ' + str(more)[-800:]}", flush=True)
    red += not well


def png(w, h, dot=lambda x, y: (40, 120, 200)):
    rows = b"".join(b"\0" + b"".join(bytes(dot(x, y)) for x in range(w)) for y in range(h))
    part = lambda kind, b: struct.pack(">I", len(b)) + kind + b + struct.pack(">I", zlib.crc32(kind + b))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows, 9)) + part(b"IEND", b"")


def store(name, html, picture=None, photos=()):
    home = TOP / "stores" / name
    (home / "eml").mkdir(parents=True)
    head = f"From: Ann <ann@example.test>\r\nTo: Me <me@example.test>\r\nSubject: {name}\r\nDate: Mon, 28 Dec 2026 10:00:00 +0000\r\nMessage-ID: <{name}@example.test>\r\nMIME-Version: 1.0\r\n"
    page = base64.encodebytes(html.encode()).decode().replace("\n", "\r\n")
    if picture is None: m = head + f"Content-Type: text/html; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n{page}\r\n"
    else: m = head + f"Content-Type: multipart/related; boundary=x\r\n\r\n--x\r\nContent-Type: text/html; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n{page}\r\n--x\r\nContent-Type: image/png\r\nContent-ID: <p@example.test>\r\nContent-Transfer-Encoding: base64\r\n\r\n{base64.encodebytes(picture).decode()}--x--\r\n"
    if photos:
        m = head + f"Content-Type: multipart/related; boundary=x\r\n\r\n--x\r\nContent-Type: text/html; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n{page}\r\n"
        for n, one in enumerate(photos): m += f"--x\r\nContent-Type: image/jpeg\r\nContent-ID: <p{n}@example.test>\r\nContent-Transfer-Encoding: base64\r\n\r\n{base64.encodebytes(one).decode()}"
        m += "--x--\r\n"
    (home / "eml" / "1.eml").write_bytes(m.encode())
    r = subprocess.run([str(TOP / "mail.exe"), "--store", str(home / "mail.db"), "import", "--account", "home", "--address", "me@example.test", str(home / "eml")], capture_output=True, text=True, env=env)
    if r.returncode: ok(f"{name}: the message is brought in", False, r.stdout + r.stderr)
    return home / "mail.db"


def kids(parent):
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='mail-app.exe'\" | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId)\" }"], capture_output=True, text=True).stdout
    return [int(l.split()[0]) for l in out.splitlines() if l.strip() and int(l.split()[1]) == parent]


def window_of(pid, most=20):
    """The window of this process, when it is there."""
    found, kind = [], ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def each(w, _):
        p = wintypes.DWORD()
        user.GetWindowThreadProcessId(w, ctypes.byref(p))
        if p.value == pid and user.IsWindowVisible(w): found.append(w)
        return True
    end = time.monotonic() + most
    while not found and time.monotonic() < end:
        user.EnumWindows(kind(each), 0)
        time.sleep(0.1)
    return found[0] if found else None


class Open:
    def __init__(self, db, play="open", **more):
        self.p = subprocess.Popen([str(TOP / "mail-app.exe"), str(db)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**env, "MAIL_PLAY": play, **more})
        self.w = window_of(self.p.pid)
        if self.w:
            user.SetForegroundWindow(self.w)
            user.MoveWindow(self.w, 20, 10, 1500, 960, True)

    def shot(self, name=None):
        r = wintypes.RECT()
        user.GetWindowRect(self.w, ctypes.byref(r))
        im = ImageGrab.grab((r.left, r.top, r.right, r.bottom))
        if name: im.save(TOP / "shots" / f"{name}.png")
        self.at = (r.left, r.top)
        return im

    def still(self, name, most=15):
        """The picture when nothing has moved for a second."""
        before, same, end = self.shot(), 0, time.monotonic() + most
        while same < 5 and time.monotonic() < end:
            time.sleep(0.2)
            now = self.shot()
            same = same + 1 if ImageChops.difference(before, now).getbbox() is None else 0
            before = now
        return self.shot(name)

    def move(self, x, y): user.SetCursorPos(self.at[0] + x, self.at[1] + y)

    def wheel(self, clicks): user.mouse_event(0x0800, 0, 0, ctypes.c_ulong(120 * clicks & 0xffffffff), 0)

    def press(self, down): user.mouse_event(2 if down else 4, 0, 0, 0, 0)

    def close(self):
        subprocess.run(["taskkill", "/PID", str(self.p.pid)], capture_output=True)
        try: self.p.wait(20)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.p.pid)], capture_output=True)
            return False
        return True


def share(im, colour, near=30):
    """How much of the picture has this colour, and where it is."""
    d = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, colour)).convert("L").point(lambda x: 255 if x < near else 0)
    return d.getbbox(), d.histogram()[255]


# How they look, in three sizes of everything. 115 is close to the 120 percent of a laptop, and is not whole dots either.
for name in "01-newsletter", "03-outlook", "05-dark-code", "letters-shop", "09-receipt", "10-plain":
    if not (PAGES / f"{name}.html").exists(): continue
    db = store(name, (PAGES / f"{name}.html").read_text("utf-8"))
    for size in "100", "115", "130":
        w = Open(db, MAIL_SIZE=size)
        if not w.w:
            ok(f"{name}: there is a window", False)
            continue
        im = w.still(f"{name}-{size}")
        ok(f"{name} at {size}: something is drawn", len(im.crop((500, 200, 1450, 900)).getcolors(1 << 24) or []) > 20)
        w.close()

# The same when it is Windows that says how fine the screen is.
for name in "01-newsletter", "03-outlook", "letters-shop", "10-plain":
    db = store(f"{name}-dpi", (PAGES / f"{name}.html").read_text("utf-8"))
    for dpi in 115, 144:
        w = Open(db, TRY_DPI=str(dpi))
        im = w.still(f"{name}-dpi{dpi}")
        ok(f"{name} at {dpi} dots to an inch: something is drawn", len(im.crop((700, 300, 1450, 900)).getcolors(1 << 24) or []) > 20)
        w.close()

# A table in a page without a doctype, as Outlook and many newsletters send it, beside the same with one. The words have a colour of their own.
old = "<table><tr><td><span style='background:#ff00ff;color:#ff00ff'>Words of the usual size in a table</span><br><br><b>Harbour News</b><br>See you at the pier on Friday, Ida.</td></tr></table>"
for dpi in 96, 115, 144:
    wide = []
    for name, first in ("old-page", ""), ("new-page", "<!DOCTYPE html>"):
        w = Open(store(f"{name}-{dpi}", f"{first}<html><body style='margin:0;font-family:Arial'>{old}</body></html>"), TRY_DPI=str(dpi))
        box, _ = share(w.still(f"{name}-dpi{dpi}"), (255, 0, 255))
        wide.append((box[2] - box[0], box[3] - box[1]) if box else (0, 0))
        w.close()
    ok(f"a page without a doctype at {dpi}: its table has letters as large as others", wide[0][0] > 100 and abs(wide[0][0] - wide[1][0]) < 3 and abs(wide[0][1] - wide[1][1]) < 3, wide)
    print(f"      {dpi}: {wide}")

# Dots, one on and one off: when a piece is not on whole dots they are grey.
fine = png(200, 100, lambda x, y: (0, 0, 0) if (x + y) % 2 else (255, 255, 255))
DOTS = [(f"{size}", int(size) / 100, {"MAIL_SIZE": size}) for size in ("100", "115", "130")] + [(f"dpi{d}", d / 96, {"TRY_DPI": str(d)}) for d in (96, 115, 120, 144, 168)]
for size, k, more in DOTS:
    w = Open(store(f"fine-{size}", f"<body style='margin:0;background:#fff'><p style='margin:7px'>Lines of one dot</p><img src='cid:p@example.test' style='display:block;width:{200 / k}px;height:{100 / k}px'><div style='height:500px;background:#fff'></div><div style='height:1px;background:#f00'></div><div style='height:900px;background:#0af'></div>", fine), **more)
    w.still(None)
    for n, clicks in enumerate((0, -1, -2)):
        w.move(900, 600)
        if clicks: w.wheel(clicks)
        im = w.still(f"fine-{size}-{n}").convert("RGB")
        grey = sum(c for c, (r, g, b) in im.crop((400 if k < 1.7 else 60, 100, 1480, 940)).getcolors(1 << 24) if abs(r - 128) < 90 and abs(r - g) < 6 and abs(g - b) < 6)
        black = sum(c for c, p in im.crop((400 if k < 1.7 else 60, 100, 1480, 940)).getcolors(1 << 24) if p == (0, 0, 0))
        if n == 0: ok(f"fine at {size}: the dots are sharp", black > 9000 and grey < 9000, f"black {black}, grey {grey}")
        # The large blue part is one colour from its top to its end, over the edges of the pieces.
        box, many = share(im, (0, 0xaa, 0xff), 3)
        if box: ok(f"fine at {size}, {n}: no line between the pieces", many == (box[2] - box[0]) * (box[3] - box[1]), f"{many} of {box}")
    w.close()

# The wheel, quickly through a long message and back.
rows = "".join(f"<p style='margin:0;height:40px;background:{'#eef' if n % 2 else '#fee'}'>Line {n} of a long message</p>" for n in range(1500))
w = Open(store("long", f"<body style='margin:0'>{rows}</body>"))
first = w.still("long-0")
w.move(900, 600)
empty = 0
for n in range(60):
    w.wheel(-6)
    time.sleep(0.03)
    if n % 10 == 5: w.shot(f"long-moving-{n}")
end = w.still("long-1")
ok("long: the wheel moves it", ImageChops.difference(first, end).getbbox() is not None)
for colour in ((0xee, 0xee, 0xff), (0xff, 0xee, 0xee)): ok(f"long: it is drawn far down {colour}", share(end, colour, 4)[1] > 20_000, share(end, colour, 4))
for n in range(80):
    w.wheel(6)
    time.sleep(0.02)
back = w.still("long-2")
d = ImageChops.difference(first.crop((420, 200, 1480, 900)), back.crop((420, 200, 1480, 900))).getbbox()
ok("long: back at the top it looks as it did", d is None, d)
# What draws it is stopped from outside, as when the system does it.
these = kids(w.p.pid)
ok("long: one process draws", len(these) == 1, these)
for k in these: subprocess.run(["taskkill", "/F", "/PID", str(k)], capture_output=True)
for n in range(30):
    w.wheel(-9)
    time.sleep(0.03)
im = w.still("long-stopped")
ok("long: the window goes on when what draws has stopped", w.p.poll() is None)
ok("long: and there is something in it", len(im.crop((500, 200, 1450, 900)).getcolors(1 << 24) or []) > 20)
ok("long: it closes", w.close())

# A click on a link, and words that are marked and copied.
w = Open(store("link", "<body style='margin:0;font:24px Arial'><div style='background:#ff00ff;width:300px;height:80px'><a href='https://example.com/there' style='display:block;height:80px;color:#ff00ff'>there</a></div><p>These words are marked</p></body>"))
im = w.still("link-0")
box, _ = share(im, (255, 0, 255))
ok("link: it is drawn", box is not None)
if box:
    w.move((box[0] + box[2]) // 2, (box[1] + box[3]) // 2)
    now = w.still("link-over")
    ok("link: where it goes is shown under the pointer", ImageChops.difference(im, now).getbbox() is not None)
    im = now
    before = set(subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout.count(n) * 1000 + i for i, n in enumerate(("msedge.exe", "chrome.exe", "firefox.exe", "iexplore.exe")))
    w.press(True); w.press(False)
    time.sleep(6)
    after = set(subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout.count(n) * 1000 + i for i, n in enumerate(("msedge.exe", "chrome.exe", "firefox.exe", "iexplore.exe")))
    ok("link: a click opens the browser", before != after, (before, after))
    for n in ("msedge.exe", "chrome.exe", "firefox.exe"): subprocess.run(["taskkill", "/F", "/IM", n], capture_output=True)
    user.SetForegroundWindow(w.w)
    time.sleep(1)
    w.move(box[0] + 2, box[3] + 40)
    w.press(True)
    for x in range(0, 400, 20):
        w.move(box[0] + 2 + x, box[3] + 40)
        time.sleep(0.02)
    w.press(False)
    w.still("link-marked")
    for key, up in ((0x11, 0), (0x43, 0), (0x43, 2), (0x11, 2)): user.keybd_event(key, 0, up, 0)
    time.sleep(1)
    said = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard"], capture_output=True, text=True).stdout.strip()
    ok("link: what was marked is copied", "words are marked" in said, repr(said))
w.close()

# One that would take for ever, and one that is very deep. Then the text is shown, and the window goes on.
for name, html in (("for-ever", "<div style='display:flex;flex-direction:column'>" * 40 + "The text of it" + "</div>" * 40), ("deep", "<table><tr><td>" * 24 + "The text of it" + "</td></tr></table>" * 24),
                   ("grids", "<div style='display:grid;grid-template-columns:auto 1fr;height:100%'>" * 40 + "The text of it" + "</div>" * 40),
                   ("wraps", "<div style='display:flex;flex-wrap:wrap;height:90%;align-items:stretch'>" * 40 + "The text of it" + "</div>" * 40),
                   ("fits", "<div style='float:left;width:fit-content;min-width:min-content'>" * 40 + "The text of it" + "</div>" * 40),
                   ("many", "The text of it" + "<table><tr><td><div style='display:flex;filter:blur(2px)'>a<span>b</span></div></td></tr></table>" * 12000)):
    w = Open(store(name, f"<body><p style='background:#ff00ff'>Before</p>{html}</body>"))
    time.sleep(8)
    im = w.still(f"{name}-0")
    ok(f"{name}: there is something to read", w.p.poll() is None and len(im.crop((690, 200, 1450, 300)).getcolors(1 << 24) or []) > 5)
    print(f"      {name}: shown as {'HTML' if share(im, (255, 0, 255))[1] > 500 else 'text'}")
    ok(f"{name}: it closes", w.close())

# Photos as a phone or a camera takes them: how long it is until they are seen, and how much memory what draws them has had at most.
for name, wide, high, count in ("photos-12", 4000, 3000, 5), ("photos-24", 6000, 4000, 5):
    ramp = Image.linear_gradient("L").resize((wide, high))
    grain = Image.effect_noise((wide // 4, high // 4), 40).resize((wide, high))
    raw = io.BytesIO()
    Image.merge("RGB", (ramp, grain, ramp.transpose(Image.Transpose.FLIP_TOP_BOTTOM))).save(raw, "JPEG", quality=80)
    began = time.monotonic()
    w = Open(store(name, "<body style='margin:0'><p style='margin:0;height:20px;background:#ff00ff'></p>" + "".join(f"<img src='cid:p{n}@example.test' width=400 style='display:block'>" for n in range(count)) + "</body>", photos=[raw.getvalue()] * count))
    opened, seen = time.monotonic(), None
    while seen is None and time.monotonic() - opened < 20:
        if share(w.shot(), (255, 0, 255))[1] > 500: seen = time.monotonic() - opened
        time.sleep(0.1)
    im = w.still(f"{name}-0")
    most = 0
    for k in kids(w.p.pid): most = max(most, int(subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {k}).PeakPagedMemorySize64"], capture_output=True, text=True).stdout.strip() or 0))
    print(f"      {name}: {len(raw.getvalue())} bytes each, seen after {seen and round(seen, 1)} s, what draws had {most // 1048576} MB at most")
    ok(f"{name}: they are shown as HTML", seen is not None)
    ok(f"{name}: what draws them had less than 700 MB", 0 < most < 700 * 1048576, most)
    ok(f"{name}: it closes", w.close())

# A page that takes for ever: at the word in the first one, this trial makes what draws stand still, see still.py. The rule in the second looks for a
# `b` before nine paragraphs, and there is none. An engine that tries every choice of nine never ends, and one that does not shows the page.
# After the time that a message has, what draws is stopped and the text is shown. Meanwhile the window answers.
for name, rule, first in (("hangs", "p", "trystandstill"), ("chooses", "b~p~p~p~p~p~p~p~p~p", "Before")):
    hang = f"<style>{rule}{{color:red}}</style><p style='background:#ff00ff'>{first}</p>" + "<p>The text of it</p>" * 400
    began = time.monotonic()
    w = Open(store(name, f"<body>{hang}</body>"))
    drew = set()
    slow, words, frames = 0.0, None, 0
    while time.monotonic() - began < 40:
        drew |= set(kids(w.p.pid))
        a = time.monotonic()
        answered = ctypes.c_size_t()
        if not user.SendMessageTimeoutW(w.w, 0, 0, 0, 2, 2000, ctypes.byref(answered)): slow = 9.0
        slow, frames = max(slow, time.monotonic() - a), frames + 1
        im = w.shot()
        if words is None and len(im.crop((690, 200, 1450, 300)).getcolors(1 << 24) or []) > 5:
            words = time.monotonic() - began
            w.shot(f"{name}-first")
        if words is not None and time.monotonic() - began > words + 5: break
    im = w.still(f"{name}-0")
    left = set(kids(w.p.pid)) & drew
    print(f"      {name}: words after {words and round(words, 1)} s, asked {frames} times, slowest answer {slow:.2f} s, drew {len(drew)}, still there {len(left)}")
    ok(f"{name}: there is something to read", words is not None)
    page = share(im, (255, 0, 255))[1] >= 500
    print(f"      {name}: shown as {'HTML' if page else 'text'}")
    if name == "hangs":
        ok(f"{name}: the text is shown and not the page", not page)
        ok(f"{name}: something had begun to draw it", len(drew) > 0)
        ok(f"{name}: what drew it is stopped", not left, left)
    ok(f"{name}: the window answers all the time", slow < 1.0, slow)
    ok(f"{name}: it closes", w.close())

# The scale of Windows itself, set as its settings do it. Steps are counted from what Windows recommends.
class Ask(ctypes.Structure): _fields_ = [("type", ctypes.c_int32), ("size", ctypes.c_uint32), ("low", ctypes.c_uint32), ("high", ctypes.c_int32), ("id", ctypes.c_uint32), ("a", ctypes.c_int32), ("b", ctypes.c_int32), ("c", ctypes.c_int32)]


def screen():
    n, m = ctypes.c_uint32(), ctypes.c_uint32()
    user.GetDisplayConfigBufferSizes(2, ctypes.byref(n), ctypes.byref(m))
    paths, modes = (ctypes.c_uint32 * (18 * max(n.value, 1)))(), (ctypes.c_uint32 * (16 * max(m.value, 1)))()
    said = user.QueryDisplayConfig(2, ctypes.byref(n), paths, ctypes.byref(m), modes, None)
    return None if said or not n.value else (paths[0], ctypes.c_int32(paths[1]).value, paths[2])


db, at = store("scaled", (PAGES / "03-outlook.html").read_text("utf-8")), screen()
if at is None: print("      Windows does not say which screen there is")
else:
    now = Ask(-3, 32, *at)
    said = user.DisplayConfigGetDeviceInfo(ctypes.byref(now))
    print(f"      Windows says {said}: least {now.a}, now {now.b}, most {now.c}")
    for step in range(now.b + 1, min(now.c, now.b + 3) + 1):
        to = Ask(-4, 24, *at, step)
        said = user.DisplayConfigSetDeviceInfo(ctypes.byref(to))
        time.sleep(4)
        w = Open(db)
        dpi = user.GetDpiForWindow(w.w) if w.w else 0
        print(f"      step {step}: Windows says {said}, and the window has {dpi} dots to an inch")
        if w.w and dpi > 96:
            im = w.still(f"windows-{dpi}")
            ok(f"Windows at {dpi}: something is drawn", len(im.crop((im.width // 2, im.height // 3, im.width - 60, im.height - 60)).getcolors(1 << 24) or []) > 20)
        w.close()
        if w.w and dpi > 96:
            k = dpi / 96
            w = Open(store(f"fine-windows-{dpi}", f"<body style='margin:0;background:#fff'><img src='cid:p@example.test' style='display:block;width:{200 / k}px;height:{100 / k}px'>", fine))
            im = w.still(f"fine-windows-{dpi}").convert("RGB")
            black = sum(c for c, p in im.crop((400 if k < 1.7 else 60, 100, 1480, 940)).getcolors(1 << 24) if p == (0, 0, 0))
            ok(f"Windows at {dpi}: the dots are sharp", black > 9000, black)
            w.close()
    user.DisplayConfigSetDeviceInfo(ctypes.byref(Ask(-4, 24, *at, now.b)))
sys.exit(1 if red else 0)

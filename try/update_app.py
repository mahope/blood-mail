"""Whether a program without a window becomes its next version, and stays without one: python try/update_app.py FOLDER OUT NEXT"""
import gzip
import hashlib
import http.server
import importlib.util
import io
import json
import os
import pathlib
import subprocess
import sys
import tarfile
import threading
import time

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent.parent / "scripts"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


t = load("t", HERE / "background-try.py")
cases = load("cases", HERE / "ed25519-cases.py")
NEXT = pathlib.Path(sys.argv[3]).resolve()


class Page(http.server.BaseHTTPRequestHandler):
    text = file = b""

    def do_GET(self):
        data = self.text if self.path == "/update.txt" else self.file
        part = self.headers.get("Range")
        if part:
            begin, end = part.removeprefix("bytes=").split("-")
            some = data[int(begin):int(end) + 1 if end else len(data)]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {begin}-{int(begin) + len(some) - 1}/{len(data)}")
        else:
            some = data
            self.send_response(200)
        self.send_header("Content-Length", str(len(some)))
        self.end_headers()
        self.wfile.write(some)

    def log_message(self, *_): pass


def publish():
    version = subprocess.run([str(NEXT / "mail.exe"), "version", "--json"], capture_output=True, text=True, timeout=60)
    said = json.loads(version.stdout)
    raw, holds = io.BytesIO(), []
    describe = lambda name, data, **more: {"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), **more}
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as a:
        for f in sorted(x for x in NEXT.rglob("*") if x.is_file()):
            name, data = f.relative_to(NEXT).as_posix(), f.read_bytes()
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755 if name.endswith(".exe") else 0o644
            a.addfile(info, io.BytesIO(data))
            holds.append(describe(name, data))
    Page.file = gzip.compress(raw.getvalue(), 1)
    release = {"format": 1, "version": said["version"], "date": "2026-12-30", "from": "0.1.0", "store": said["store"], "news": ["Invented for a test"], "share": 100, "urgent": False,
               "files": [{"system": "windows-x64", **describe("a.tar.gz", Page.file, holds=holds)}]}
    body = json.dumps(release).encode()
    Page.text = cases.sign(bytes(range(32)), b"mail release 1\n" + body)[1].hex().encode() + b"\n" + body
    return said["version"]


def apps():
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='mail-app.exe'\" | ForEach-Object { \"$($_.ProcessId)|$($_.ExecutablePath)\" }"], capture_output=True, text=True)
    return {int(l.split("|")[0]): l.split("|")[1].strip() for l in r.stdout.splitlines() if "|" in l}


def with_a_window(version, backup):
    """Windows started it, the owner opened the window, and asks for the new version there."""
    import shutil
    print("== with_a_window")
    time.sleep(2)
    shutil.rmtree(t.FOLDER)
    shutil.copytree(backup, t.FOLDER)
    shutil.rmtree(t.HERE)
    t.HERE.mkdir(parents=True)
    subprocess.run([sys.executable, str(HERE / "demo-store.py"), str(t.MAIL), str(t.STORE)], check=True)
    t.choose(stays="yes", stay_told="yes")
    p = t.start("--tray")
    t.say("it starts without a window", t.until(lambda: len(t.windows(p.pid)[1]) == 1) and not t.windows(p.pid)[0])
    time.sleep(3)
    again = t.start()
    t.say("the owner opens the window", t.opened(p))
    again.wait(15)
    time.sleep(2)
    asks = subprocess.Popen([str(t.MAIL), "--store", str(t.STORE), "update"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    inside = f"versions{os.sep}{version}"
    new = lambda: [pid for pid, path in apps().items() if inside in path.replace("/", os.sep)]
    t.say("the next version runs", t.until(new, 90))
    time.sleep(14)
    n = new()
    t.say("it has the window, and keeps it", len(n) == 1 and len(t.windows(n[0])[0]) == 1)
    t.picture("16-updated-with-a-window")
    t.say("the trial is over", "trial" not in (t.FOLDER / "versions" / "state").read_text())
    if n: t.U.PostMessageW(t.windows(n[0])[1][0], t.CLOSE, 0, 0)
    t.say("quitting ends all of them", t.until(lambda: not apps(), 20), apps())
    if asks.poll() is None: asks.kill()


def main():
    import shutil
    backup = t.OUT.parent / "programs-before"
    shutil.copytree(t.FOLDER, backup)
    if t.HERE.exists(): shutil.rmtree(t.HERE)
    t.HERE.mkdir(parents=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["MAIL_UPDATE_FROM"] = f"http://127.0.0.1:{server.server_port}/update.txt"
    subprocess.run([sys.executable, str(HERE / "demo-store.py"), str(t.MAIL), str(t.STORE)], check=True)
    version = publish()
    t.choose(stays="yes", stay_told="yes")
    p = t.start()
    t.say("the window opens", t.opened(p))
    time.sleep(2)
    t.close(p)
    time.sleep(2)
    print("before:", apps())
    seen = []
    done = threading.Event()

    def look():
        # How long a window is there meanwhile.
        while not done.is_set():
            for pid in list(ids):
                if t.windows(pid)[0]: seen.append(time.monotonic())
            time.sleep(0.05)
    ids = set(apps())
    threading.Thread(target=look, daemon=True).start()
    began = time.monotonic()
    asks = subprocess.Popen([str(t.MAIL), "--store", str(t.STORE), "update"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    inside = f"versions{os.sep}{version}"
    def is_new():
        now = apps()
        ids.update(now)
        return any(inside in path.replace("/", os.sep) for path in now.values())
    t.say("the next version runs", t.until(is_new, 90), f"{time.monotonic() - began:.0f} s")
    print("after:", apps())
    time.sleep(12)
    is_new()
    done.set()
    new = [pid for pid, path in apps().items() if inside in path.replace("/", os.sep)]
    t.say("it has no window", bool(new) and not any(t.windows(pid)[0] for pid in ids), f"a window was seen for {seen[-1] - seen[0]:.1f} s" if seen else "no window was seen")
    t.say("it hears", bool(new) and len(t.windows(new[0])[1]) == 1 and t.has_icon(t.windows(new[0])[1][0]))
    state = (t.FOLDER / "versions" / "state").read_text()
    t.say("the trial is over", "trial" not in state, state[:300])
    try: print("update said:", asks.communicate(timeout=30)[0][:300])
    except subprocess.TimeoutExpired: asks.kill()
    print("version:", t.mail("version")[1][:200])
    again = t.start()
    t.say("starting the installed one shows the window of the new one", bool(new) and t.until(lambda: len(t.windows(new[0])[0]) == 1, 20))
    t.say("and ends", t.until(lambda: again.poll() is not None, 15), again.returncode)
    time.sleep(2)
    t.picture("11-updated")
    if new:
        t.U.PostMessageW(t.windows(new[0])[1][0], t.CLOSE, 0, 0)
        t.say("quitting ends all of them", t.until(lambda: not apps(), 20), apps())
    subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
    with_a_window(version, backup)
    subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
    print(f"{len(t.wrong)} wrong", *t.wrong, sep="\n  ")
    return 1 if t.wrong else 0


if __name__ == "__main__": sys.exit(main())

#!/usr/bin/env python3
"""Lets the real command line become its next version, and go back, with a page on this computer and the keys for tests.

Usage: scripts/update-try.py FOLDER, with FOLDER/0.1.0/mail and so on, from scripts/update-try.sh. It uses invented mail,
leaves nothing behind, and works in the same way on Windows.
"""
import gzip
import hashlib
import http.server
import importlib.util
import io
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

WINDOWS = os.name == "nt"
END = ".exe" if WINDOWS else ""
SYSTEM = "windows-x64" if WINDOWS else "linux-x64"
SEED = bytes(range(32))  # The first key for tests in update/keys.blood.
PURPOSE = b"mail release 1\n"
MAIL = b"From: Bo <bo@example.test>\r\nTo: me@example.test\r\nSubject: %s\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\nMessage-ID: <%s@example.test>\r\n\r\nHello.\r\n"

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("cases", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ed25519-cases.py"))
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)


def check(ok, what, more=""):
    if not ok:
        raise SystemExit(f"FAIL: {what}\n{more}")
    print(f"ok    {what}", flush=True)


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Page(http.server.BaseHTTPRequestHandler):
    """One release: its signed text, and its file in the parts that are asked for."""

    protocol_version = "HTTP/1.1"
    text = b""
    file = b""

    def do_GET(self):
        body, code, extra = Page.text, 200, None
        if self.path != "/update.txt":
            first, last = (int(n) for n in self.headers["Range"][6:].split("-"))
            body, code = Page.file[first : last + 1], 206
            extra = f"bytes {first}-{first + len(body) - 1}/{len(Page.file)}"
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        if extra:
            self.send_header("Content-Range", extra)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def publish(folder, version):
    """Makes this version the newest one on the page."""
    with open(os.path.join(folder, version, "mail" + END), "rb") as f:
        program = f.read()
    said = json.loads(subprocess.run([os.path.join(folder, version, "mail" + END), "version", "--json"], capture_output=True, check=True).stdout)
    assert said["version"] == version, said
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as t:
        info = tarfile.TarInfo("mail" + END)
        info.size, info.mode = len(program), 0o755
        t.addfile(info, io.BytesIO(program))
    Page.file = gzip.compress(raw.getvalue(), 1)
    describe = lambda name, data, **more: {"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), **more}
    release = {
        "format": 1, "version": version, "date": "2026-12-24", "from": "0.1.0", "store": said["store"], "news": ["Invented for a test"], "share": 100, "urgent": False,
        "files": [{"system": SYSTEM, **describe("a.tar.gz", Page.file, holds=[describe("mail" + END, program)])}],
    }
    body = json.dumps(release).encode()
    Page.text = cases.sign(SEED, PURPOSE + body)[1].hex().encode() + b"\n" + body


def main():
    folder = os.path.abspath(sys.argv[1])
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    home = tempfile.mkdtemp(prefix="mail-update-")
    daemon = None
    try:
        root = os.path.join(home, "program")
        os.mkdir(root, 0o700)
        program = os.path.join(root, "mail" + END)
        shutil.copy2(os.path.join(folder, "0.1.0", "mail" + END), program)
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=os.path.join(home, "config"), XDG_STATE_HOME=os.path.join(home, "state"), LOCALAPPDATA=home, APPDATA=home)
        env["MAIL_UPDATE_FROM"] = f"http://127.0.0.1:{server.server_port}/update.txt"
        store = os.path.join(home, "mail.db")

        def run(*args, well=True):
            r = subprocess.run([program, "--store", store, *args], capture_output=True, env=env, timeout=120)
            out = r.stdout.decode() + r.stderr.decode()
            check((r.returncode == 0) == well, "mail " + " ".join(a if len(a) < 40 else "FILE" for a in args) + ("" if well else " is refused"), out)
            return out

        def add(name):
            path = os.path.join(home, name + ".eml")
            with open(path, "wb") as f:
                f.write(MAIL % (name.encode(), name.encode()))
            run("import", path)

        def has(*names):
            said = run("list")
            check(all(n in said for n in names), "the mail is there: " + ", ".join(names), said)

        def state():
            with open(os.path.join(root, "versions", "state"), encoding="utf-8") as f:
                return f.read()

        add("first")
        publish(folder, "0.1.1")
        # Nothing has been asked for before this, so nothing is known yet.
        begin = time.time()
        said = run("update")
        check(said.endswith("Updated to 0.1.1\n"), f"it is updated, in {time.time() - begin:.1f} s", said)
        check("0.1.1" in run("version") and "trial" not in state(), "the new version runs, and has proved itself", state())
        has("first")
        check("newest" in run("update"), "there is nothing newer")
        run("update", "back")
        check("0.1.0" in run("version"), "the version before is back")
        check("did not work" in run("update", well=False), "the one that was left is not taken again")
        run("update", "back", well=False)

        daemon = subprocess.Popen([program, "--store", store, "daemon"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        check(daemon.stdout.readline().strip() == b"ready", "a daemon runs")
        publish(folder, "0.1.2")
        check("0.1.2 is out" in run("update", "--check"), "a new version is told about")
        check("0.1.0" in run("version"), "and nothing is changed by that")
        said = run("update", well=False)
        check("still 0.1.0" in said, "a daemon tries a version that does not work, and comes back as it was", said)
        check("bad 0.1.2" in state() and not [n for n in os.listdir(home) if n.endswith(".before")], "that version is not tried again, and the store has its copy back", state())
        has("first")
        twice = lambda: sorted(n for n in os.listdir(home) if n.startswith("mail.db.original"))
        check(len(twice()) >= 1 and "new" not in "".join(twice()), "a second copy stays that nothing puts back", str(twice()))
        for name in twice():
            with sqlite3.connect(os.path.join(home, name)) as db:
                check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)] and db.execute("SELECT count(*) FROM messages").fetchone() == (1,), "it is whole, and has the mail")
            db.close()
            check(WINDOWS or os.stat(os.path.join(home, name)).st_mode & 0o777 == 0o600, "only the owner can read it")
        failed = {n: digest(os.path.join(home, n)) for n in twice()}
        # The times of files are compared in whole seconds.
        time.sleep(1.1)
        add("second")
        publish(folder, "0.1.3")
        begin = time.time()
        said = run("update")
        check(said.endswith("Updated to 0.1.3\n"), f"the daemon comes back as a version that changed the store, in {time.time() - begin:.1f} s", said)
        check(daemon.poll() is None, "it is the same process, for whoever started it")
        check({n: digest(os.path.join(home, n)) for n in twice()} == failed, "its own second copy is gone, and the one from the trial that failed is as it was", str(twice()))
        add("third")
        has("first", "second", "third")
        said = run("update", "back", well=False)
        check("cannot use the store any more" in said and "update back copy" in said, "a changed store cannot be used by the version before, and it says so and that there is a copy", said)
        has("first", "second", "third")
        if not WINDOWS:
            daemon.send_signal(signal.SIGTERM)
            check(daemon.wait(20) == 0, "the daemon stops when it is told to")
            check("0.1.3" in run("version"), "and the next start is the new version")
            has("first", "second", "third")
            files = lambda: sorted(n for n in os.listdir(home) if n.startswith("mail.db.") and n.split(".")[2] in ("before", "kept") and not n.endswith(".lock"))
            check(files() == ["mail.db.kept", "mail.db.kept.from"] and os.stat(store + ".kept").st_mode & 0o777 == 0o600, "the copy is kept, and only the owner can read it", str(files()))
            said = run("update", "back", "copy")
            check("This is lost" in said and "0.1.3" in run("version"), "what is lost is said first, and nothing is done", said)
            day = json.loads(run("update", "back", "copy", "--json"))["copy"]
            run("update", "back", "copy", "2000-01-01", well=False)
            said = run("update", "back", "copy", day)
            check(said.endswith("the version that was installed is used again\n") and "0.1.0" in run("version"), "the owner goes back to the copy", said)
            has("first", "second")
            check("third" not in run("list") and files() == [], "what came since is gone, and so is the copy", str(files()))
            check("bad 0.1.3" not in state() and "only told about" in run("update", "auto"), "the new version is not called bad, and does not come by itself", state())
            said = run("update")
            check(said.endswith("Updated to 0.1.3\n") and files() == ["mail.db.kept", "mail.db.kept.from"], "it can be put in place again", said)
            has("first", "second")
        print("\neverything held")
    finally:
        if daemon and daemon.poll() is None:
            daemon.kill()
            daemon.wait()
        server.shutdown()
        # On Windows a program that just ended can still be held for a moment.
        for _ in range(20):
            shutil.rmtree(home, ignore_errors=True)
            if not os.path.exists(home):
                break
            time.sleep(0.2)


if __name__ == "__main__":
    main()

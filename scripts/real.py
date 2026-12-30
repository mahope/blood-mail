# Starts a built file in Windows with invented mail. real.py FOLDER ARCHIVE. Every line that begins with RED is a mistake.
import hashlib, json, os, pathlib, subprocess, sys, tarfile, time

top, archive = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
red = 0


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what} {more}", flush=True)
    red += not well


print("SUM", hashlib.sha256(archive.read_bytes()).hexdigest(), archive.name, flush=True)
program, store = top / "Programs" / "Blood Mail", top / "mail" / "mail.db"
program.mkdir(parents=True)
store.parent.mkdir()
(top / "roam").mkdir()
with tarfile.open(archive) as t: t.extractall(program, filter="data")
env = {**os.environ, "LOCALAPPDATA": str(top), "APPDATA": str(top / "roam")}


def mail(*words):
    r = subprocess.run([str(program / "mail.exe"), "--store", str(store), *words], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=120)
    ok("mail " + words[0], r.returncode == 0, "" if r.returncode == 0 else (r.stdout + r.stderr).decode("utf-8", "replace")[-400:])
    return r.stdout.decode("utf-8", "replace")


def running(): return subprocess.run(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq mail-app.exe"], capture_output=True, text=True).stdout.count('"mail-app.exe"')


def closes():
    subprocess.run(["taskkill", "/IM", "mail-app.exe"], capture_output=True)
    for _ in range(80):
        if not running(): break
        time.sleep(0.25)
    ok("it closes when it is asked", running() == 0)


# The first time there is no store at all.
p = subprocess.Popen([str(program / "mail-app.exe")], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(25)
ok("the window runs after 25 seconds, with nothing there", p.poll() is None and running() > 0, f"{running()} processes, ended with {p.poll()}")
closes()
ok("it made a store", store.exists())
about = json.loads(mail("version", "--json"))
ok("the version and the format", about["version"] == "0.1.7" and about["store"] == 19, str(about))
eml = top / "eml"
eml.mkdir()
(eml / "1.eml").write_bytes(b"From: Ann <ann@example.test>\r\nTo: me@example.test\r\nSubject: One\r\nDate: Mon, 28 Dec 2026 10:00:00 +0000\r\nMessage-ID: <a@example.test>\r\nMIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<table><tr><td>Hello</td></tr></table>\r\n")
mail("import", "--account", "home", "--address", "me@example.test", "--unread", str(eml))
ok("the message is there", "One" in mail("list", "--json"))
ok("and is found", "One" in mail("search", "from:ann is:unread", "--json"))
for what in "with one message", "and once more":
    p = subprocess.Popen([str(program / "mail-app.exe")], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(25)
    ok(f"the window runs after 25 seconds, {what}", p.poll() is None and running() > 0, f"{running()} processes, ended with {p.poll()}")
    ok("it answers", "One" in mail("list", "--json"))
    closes()
ok("no log is left beside the store", not pathlib.Path(str(store) + "-wal").exists())
ok("it is still the version that was put there", json.loads(mail("version", "--json"))["version"] == "0.1.7", str(sorted(x.name for x in program.iterdir())))
print("ALL GREEN" if not red else f"{red} RED")
sys.exit(1 if red else 0)

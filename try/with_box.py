"""The parts of the trial that need a server: python try/with_box.py FOLDER OUT BOX"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("t", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "background-try.py")
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)
box = subprocess.Popen([sys.argv[3]], stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
URL = box.stderr.readline().strip()
print("server", URL)
BALLOON_CLICKED = 0x405


def control(what):
    with urllib.request.urlopen(f"{URL}/control/{what}", timeout=10) as r: return json.load(r)


def sent(): return control("sent")["sent"]


def new_store(messages=3):
    for f in t.HERE.glob("*"):
        if f.is_file(): f.unlink()
    t.choose(stays="yes", stay_told="yes")
    if messages: control(f"new/{messages}/Old_mail")
    r = subprocess.run([str(t.MAIL), "--store", str(t.STORE), "account", "add", "work", URL, "ann", "--address", "ann@example.test"], input="correct horse\n", capture_output=True, text=True, timeout=60)
    t.say("the account is added", r.returncode == 0, (r.stdout + r.stderr).strip()[:200])


def drafts(): return t.mail("drafts", "--json")[1]


def sends(subject):
    """Has the window write and send a message, and comes back when it is on its way."""
    p = t.start(play=f"new to:bo@example.test subject:{subject} write:Hello send")
    t.opened(p)
    t.say("it is written", t.until(lambda: subject in drafts(), 40))
    ok = t.until(lambda: subject not in drafts(), 40)
    t.say("it is on its way", ok)
    if not ok: t.picture(f"not-sent-{subject}")
    return p


def takes_its_time():
    """F5: what was just sent is not hurried by closing the window, and leaves once."""
    p = sends("Intime")
    before = sent()
    closed = time.monotonic()
    t.close(p)
    t.picture("6-sent-and-closed")
    time.sleep(2.5)
    t.say("closing the window does not send it sooner", sent() == before, f"{sent() - before} sent")
    left = t.until(lambda: sent() == before + 1, 25)
    t.say("it leaves by itself with no window", left, f"{time.monotonic() - closed:.1f} s after the window was closed")
    time.sleep(8)
    t.say("and only once", sent() == before + 1, sent() - before)
    t.quit(p)


def quit_waits():
    p = sends("Quitting")
    before = sent()
    t.close(p)
    took = t.quit(p)
    t.say("quitting beside the clock waits until it has left", took is not None and took > 3 and sent() == before + 1, f"{took} s, {sent() - before} sent")
    p = t.start()
    t.opened(p)
    time.sleep(12)
    t.say("and it is not sent again", sent() == before + 1, sent() - before)
    t.quit(p)


def told():
    try: return (t.HERE / "mail.db.told").read_text()
    except OSError: return ""


def new_mail():
    t.choose(stays="yes", stay_told="yes", telling="all")
    p = t.start()
    t.opened(p)
    t.say("the first time is written down", t.until(lambda: told().startswith("1|"), 30), told()[:80])
    t.say("the old mail is fetched", t.until(lambda: "Old mail 3" in t.mail("list")[1], 30))
    time.sleep(4)
    t.close(p)
    time.sleep(1)
    t.picture("7-before-new-mail")
    was = told()
    began = time.monotonic()
    control("new/1/Come_and_see")
    t.say("new mail comes with no window", t.until(lambda: "Come and see" in t.mail("list")[1], 30))
    t.say("and is told", t.until(lambda: told() != was, 15), f"{time.monotonic() - began:.1f} s after it came")
    for n in range(4):
        time.sleep(0.7)
        t.picture(f"7-new-mail-{n}")
    hidden = t.windows(p.pid)[1][0]
    t.U.PostMessageW(hidden, t.FROM_ICON, 0, BALLOON_CLICKED)
    t.say("a click opens the window", t.opened(p))
    time.sleep(2.5)
    t.picture("8-opened-from-message")
    t.close(p)
    time.sleep(1)
    control("new/40/Many")
    time.sleep(7)
    t.picture("9-forty")
    after = told()
    t.quit(p)
    p = t.start("--tray")
    time.sleep(8)
    t.say("after a new start nothing is told again", told() == after)
    t.picture("9-started-again")
    U = t.U
    U.PostMessageW(t.windows(p.pid)[1][0], t.FROM_ICON, 0, 0x400)
    t.opened(p)
    time.sleep(4)
    t.picture("10-badge")
    t.quit(p)


def main():
    if not t.HERE.exists(): t.HERE.mkdir(parents=True)
    new_store()
    for part in (new_mail, takes_its_time, quit_waits):
        print(f"== {part.__name__}", flush=True)
        try: part()
        except Exception as e: t.say(part.__name__, False, f"{type(e).__name__}: {e}")
        subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
        time.sleep(1)
    box.kill()
    print(f"{len(t.wrong)} wrong", *t.wrong, sep="\n  ")
    return 1 if t.wrong else 0


if __name__ == "__main__": sys.exit(main())

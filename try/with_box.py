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


def control(what):
    with urllib.request.urlopen(f"{URL}/control/{what}", timeout=10) as r: return json.load(r)


def sent(): return control("sent")["sent"]


def new_store(messages=3):
    for f in t.HERE.glob("*"): f.unlink()
    t.choose(stays="yes", stay_told="yes")
    if messages: control(f"new/{messages}/Old_mail")
    r = subprocess.run([str(t.MAIL), "--store", str(t.STORE), "account", "add", "work", URL, "ann", "--address", "ann@example.test"], input="correct horse\n", capture_output=True, text=True, timeout=60)
    t.say("the account is added", r.returncode == 0, (r.stdout + r.stderr).strip()[:200])


def is_fetched():
    code, text = t.mail("status", "--json")
    return code == 0 and '"wanted":0' in text.replace(" ", "") and '"synced":0' not in text.replace(" ", "")


def takes_its_time():
    """F5: what was just sent is not hurried by closing the window, and leaves once."""
    p = t.start(play="new to:bo@example.test subject:In_time write:Hello send")
    t.opened(p)
    began = time.monotonic()
    # The script does a step every 400 ms.
    t.until(lambda: "In time" in t.mail("outbox")[1] or time.monotonic() - began > 6, 8)
    time.sleep(1.5)
    before = sent()
    closed = time.monotonic()
    t.close(p)
    t.picture("6-sent-and-closed")
    time.sleep(2.5)
    t.say("closing the window does not send it sooner", sent() == before, f"{sent()} sent")
    left = t.until(lambda: sent() == before + 1, 25)
    t.say("it leaves by itself with no window", left, f"{time.monotonic() - closed:.1f} s after the window was closed")
    time.sleep(8)
    t.say("and only once", sent() == before + 1, sent())
    t.quit(p)


def quit_waits():
    p = t.start(play="new to:bo@example.test subject:Quit write:Hello send")
    t.opened(p)
    time.sleep(6)
    before = sent()
    t.close(p)
    took = t.quit(p)
    t.say("quitting beside the clock waits until it has left", took is not None and sent() == before + 1, f"{took} s, {sent() - before} sent")
    p = t.start()
    t.opened(p)
    time.sleep(12)
    t.say("and it is not sent again", sent() == before + 1, sent() - before)
    t.quit(p)


def new_mail():
    p = t.start()
    t.opened(p)
    t.say("the mail is fetched", t.until(is_fetched, 30))
    t.close(p)
    n = control("sent")["items"]
    control("new/1/Come_and_see")
    t.say("new mail comes with no window", t.until(lambda: "Come and see" in t.mail("list")[1], 30), n)
    time.sleep(3)
    t.picture("7-new-mail")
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
    print(t.mail("outbox")[1][:300])
    box.kill()
    print(f"{len(t.wrong)} wrong", *t.wrong, sep="\n  ")
    return 1 if t.wrong else 0


if __name__ == "__main__": sys.exit(main())

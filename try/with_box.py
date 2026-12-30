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
    r = subprocess.run([str(t.MAIL), "--store", str(t.STORE), "account", "add", "work", URL, "alice", "--address", "alice@example.test"], input="correct horse\n", capture_output=True, text=True, timeout=60)
    t.say("the account is added", r.returncode == 0, (r.stdout + r.stderr).strip()[:200])


def on_its_way():
    """The script writes and sends in less than a second, and then the store has it in line for ten."""
    code, text = t.mail("status", "--json")
    return code == 0 and any(v.get("outbox", 0) > 0 for v in all_of(json.loads(text)))


def drafts(): return t.mail("drafts", "--json")[1]


def sends(subject):
    """Has the window write and send a message, and comes back when it is on its way."""
    p = t.start(play=f"new to:bo@example.test subject:{subject} write:Hello send")
    t.opened(p)
    ok = t.until(on_its_way, 40)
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


def quit_asks():
    """Quitting beside the clock asks as the window does, and without an answer nothing leaves before its time."""
    p = sends("Quitting")
    on_its_way = time.monotonic()
    before = sent()
    t.close(p)
    time.sleep(1)
    t.U.PostMessageW(t.windows(p.pid)[1][0], t.CLOSE, 0, 0)
    t.say("quitting beside the clock opens the window to ask", t.opened(p, 5))
    time.sleep(1)
    t.picture("12-asks")
    t.say("and nothing has left", sent() == before)
    t.say("it leaves", t.until(lambda: sent() == before + 1, 20), f"{time.monotonic() - on_its_way:.1f} s after it was sent")
    t.say("not before its time", time.monotonic() - on_its_way > 8)
    t.say("and then the program ends", t.until(lambda: p.poll() is not None, 25), p.returncode)
    p = t.start()
    t.opened(p)
    time.sleep(12)
    t.say("and it is not sent again", sent() == before + 1, sent() - before)
    t.quit(p)


def stays_a_draft():
    p = sends("Keeping")
    before = sent()
    t.close(p)
    # At once, as from a program that closes every window it finds.
    t.U.PostMessageW(t.windows(p.pid)[1][0], t.CLOSE, 0, 0)
    t.say("it is asked also when the window has only just gone", t.opened(p, 5))
    time.sleep(0.7)
    t.picture("15-asks-at-once")
    t.until(lambda: t.U.GetForegroundWindow() in t.windows(p.pid)[0], 3)
    t.U.keybd_event(0x4B, 0, 0, 0)
    t.U.keybd_event(0x4B, 0, 2, 0)
    t.say("K keeps it as a draft and ends the program", t.until(lambda: p.poll() is not None, 8), p.returncode)
    t.say("it is a draft", "Keeping" in drafts() and "ended before it left" not in t.mail("status")[1])
    time.sleep(10)
    t.say("and was not sent", sent() == before, sent() - before)


def stopped():
    """As when Windows ends: nobody is asked, and nothing is hurried."""
    p = sends("Stopped")
    before = sent()
    t.close(p)
    p.kill()
    p.wait()
    time.sleep(13)
    t.say("a program that is stopped sends nothing", sent() == before, sent() - before)
    p = t.start("--tray")
    t.say("the next start has it as a draft again, also without a window", t.until(lambda: "Stopped" in drafts(), 25))
    time.sleep(12)
    t.say("and does not send it", sent() == before, sent() - before)
    t.U.PostMessageW(t.windows(p.pid)[1][0], t.FROM_ICON, 0, 0x400)
    t.opened(p)
    time.sleep(2)
    t.picture("13-said")
    began = time.monotonic()
    t.close(p)
    time.sleep(0.5)
    t.say("with nothing on its way, quitting takes no window", t.quit(p) is not None, f"{time.monotonic() - began:.1f} s")


def from_the_command_line():
    """Sent while there is no window: the store knows of it, so quitting asks about that too."""
    p = t.start("--tray")
    t.until(lambda: t.mail("status")[0] == 0, 20)
    code, text = t.mail("write", "--account", "1", "--to", "bo@example.test", "--subject", "Typed", "--body", "Hello", "--json")
    t.say("it is written", code == 0, text[:200] if code else "")
    draft = next((d["draft"] for d in all_of(json.loads(drafts())) if isinstance(d.get("draft"), int) and "Typed" in json.dumps(d)), None)
    if draft is None: print(drafts()[:500])
    before = sent()
    code, text = t.mail("send", str(draft))
    began = time.monotonic()
    t.say("it is sent", code == 0, text[:200])
    t.U.PostMessageW(t.windows(p.pid)[1][0], t.CLOSE, 0, 0)
    t.say("quitting asks about it in a window", t.opened(p, 5))
    time.sleep(1)
    t.picture("14-asks-about-typed")
    t.say("and nothing has left", sent() == before)
    t.say("it leaves", t.until(lambda: sent() == before + 1, 20), f"{time.monotonic() - began:.1f} s after it was sent")
    t.say("and then the program ends", t.until(lambda: p.poll() is not None, 25), p.returncode)


def all_of(v):
    """Every object in it."""
    if isinstance(v, dict):
        yield v
        for x in v.values(): yield from all_of(x)
    elif isinstance(v, list):
        for x in v: yield from all_of(x)


def let_messages_come():
    """A new computer holds messages back for the first hour. This asks it not to, as its owner can."""
    import winreg
    for path, name, value in ((r"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings", "NOC_GLOBAL_SETTING_ALLOW_NOTIFICATION_SOUND", 0),
                              (r"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings", "NOC_GLOBAL_SETTING_TOASTS_ENABLED", 1),
                              (r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled", 1)):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as k: winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, value)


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
    time.sleep(3.5)
    t.picture("9-forty")
    t.until(lambda: len(told().split("|")[3].split(",")) == 44, 30)
    time.sleep(1)
    after = told()
    t.quit(p)
    p = t.start("--tray")
    time.sleep(8)
    # The same time can stand in another order.
    ids = lambda text: sorted(text.split("|")[3].split(","))
    t.say("after a new start nothing is told again", ids(told()) == ids(after), f"{len(ids(after))} before, {len(ids(told()))} after, same text: {told() == after}")
    t.picture("9-started-again")
    U = t.U
    U.PostMessageW(t.windows(p.pid)[1][0], t.FROM_ICON, 0, 0x400)
    t.opened(p)
    time.sleep(4)
    t.picture("10-badge")
    t.quit(p)


def main():
    if not t.HERE.exists(): t.HERE.mkdir(parents=True)
    let_messages_come()
    new_store()
    for part in (new_mail, takes_its_time, quit_asks, stays_a_draft, stopped, from_the_command_line):
        print(f"== {part.__name__}", flush=True)
        try: part()
        except Exception as e: t.say(part.__name__, False, f"{type(e).__name__}: {e}")
        subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
        time.sleep(1)
    box.kill()
    print(f"{len(t.wrong)} wrong", *t.wrong, sep="\n  ")
    return 1 if t.wrong else 0


if __name__ == "__main__": sys.exit(main())

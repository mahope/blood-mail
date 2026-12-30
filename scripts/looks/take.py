#!/usr/bin/env python3
"""Takes a picture of each invented message in the real program and in Chrome, at the same width, and puts them beside each other.

Usage: take.py MAIL MAIL-APP OUT. It needs a screen (Xvfb), xdotool, ImageMagick and Chrome. Nothing is fetched.
"""
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MAIL, APP, OUT = (os.path.abspath(a) for a in sys.argv[1:4])
SIZE = (1400, 2000)
ROOM = 680  # What the window gives a message at this size.
CHROME = shutil.which("google-chrome") or shutil.which("chromium")


def run(*a, **k):
    return subprocess.run([str(x) for x in a], **k)


def x(*a):
    return run("xdotool", *a, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()


def in_app(home, name, look):
    env = dict(os.environ, MAIL_LOOK=look, MAIL_PLAY="open", HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t")
    with open(f"{OUT}/{name}-{look}.log", "w") as log:
        p = subprocess.Popen([APP, f"{home}/{name}.db"], env=env, stdout=log, stderr=log)
        win = ""
        for _ in range(120):
            win = x("search", "--onlyvisible", "--name", "Blood Mail").split("\n")[-1]
            if win or p.poll() is not None:
                break
            time.sleep(0.25)
        if win:
            x("windowmove", win, 0, 0)
            x("windowsize", win, *SIZE)
            x("mousemove", SIZE[0] - 6, SIZE[1] - 6)
            time.sleep(6)
            run("import", "-window", "root", "-crop", f"{SIZE[0]}x{SIZE[1]}+0+0", "+repage", f"{OUT}/{name}-app-{look}.png")
        else:
            print(name, "no window", p.poll())
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


def main():
    os.makedirs(OUT, exist_ok=True)
    work = f"{OUT}/work"
    run(sys.executable, f"{HERE}/mails.py", work, check=True)
    home = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "looks-home")
    os.makedirs(home, mode=0o700)
    names = sorted(f[:-4] for f in os.listdir(work) if f.endswith(".eml"))
    env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t")
    # Each has a store of its own, so that opening it is one step.
    for n in names:
        os.makedirs(f"{home}/{n}")
        shutil.copy(f"{work}/{n}.eml", f"{home}/{n}/")
        run(MAIL, "--store", f"{home}/{n}.db", "import", "--account", "home", "--address", "ida@example.com", f"{home}/{n}", env=env, check=True)
    for n in names:
        run(CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--host-resolver-rules=MAP * ~NOTFOUND", f"--window-size={ROOM},1900", f"--screenshot={OUT}/{n}-chrome.png", f"file://{work}/{n}.html", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for look in ("light", "dark"):
        for n in names:
            if look == "light" or n[:2] in ("03", "05", "10", "15"):
                in_app(home, n, look)
                print(n, look, flush=True)


main()

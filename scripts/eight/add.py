#!/usr/bin/env python3
# Adds accounts that only read to a Blood Mail that is open on another computer, one at a time.
#
#     python3 -I add.py LIST.json          only looks: memory, version, how many accounts there are, and which of these. No password is fetched
#     python3 -I add.py LIST.json add      adds those that are missing, and stops at the first mistake
#     python3 -I add.py LIST.json screens  says how large things are on each screen there, and nothing else. It needs neither the program nor the memory
#
# LIST.json: {"ssh": ["ssh", ..., "HOST"], "python": "python", "bw": ["bw"], "accounts": [{"address": "", "url": "imaps://HOST:993", "item": "the whole name in Bitwarden"}]}
#
# The password goes from Bitwarden through pipes to the program there. Only that one field leaves the filter. Nothing is written but yes and no,
# numbers and fixed words: what `bw`, `ssh` or the program says when something is wrong is thrown away. pc.py lies beside this file.
import json, pathlib, subprocess, sys, time

ROOM = 4_000_000_000  # bytes of memory that must be free there before each account
VERSION = "0.1.7"
WAIT = 45 * 60  # seconds for one account to have all its mail
PART = pathlib.Path(__file__).resolve().with_name("pc.py")
# One item with exactly this name, or more with the same password. Anything else gives nothing.
ONE = '[.[] | select(.name == $n) | .login.password | select(type == "string" and length > 0)] | unique | if length == 1 then .[0] else empty end'
WORDS = {"there": "kontoen findes", "password": "serveren tager ikke koden", "key": "nøglen til koderne kan ikke åbnes", "server": "serveren svarer ikke", "certificate": "serverens certifikat", "time": "det tog for lang tid", "other": "andet",
         "screens": "skærmene kan ikke ses", "memory": "for lidt fri hukommelse", "the window does not run": "programmet er ikke åbent", "version": "versionen kan ikke ses", "an update has begun": "en opdatering er i gang", "the program does not answer": "programmet svarer ikke",
         "the owner's session does not answer": "ejerens session svarer ikke", "nothing can be started in the owner's session": "der kan ikke startes noget i ejerens session"}


class Stop(Exception): pass


def say(text): print(text, flush=True)
def yes(x): return "ja" if x else "NEJ"


def there(conf, ask, secret=b"", most=90):
    """Runs pc.py on the other computer. The code and the password come on standard input, so neither is in an argument."""
    code = PART.read_bytes()
    line = [*conf["ssh"], conf.get("python", "python"), "-I", "-X", "utf8", "-c", '"import sys;f=sys.stdin.buffer;exec(compile(f.read(int(f.readline())),\'pc\',\'exec\'))"']
    try: r = subprocess.run(line, input=b"%d\n" % len(code) + code + json.dumps(ask).encode() + b"\n" + secret, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=most)
    except (OSError, subprocess.SubprocessError): raise Stop("pc'en svarede ikke i tide") from None
    try:
        answer = json.loads(r.stdout.strip().split(b"\n")[-1])
        if type(answer) is not dict: raise ValueError
    except ValueError: raise Stop("pc'en gav intet svar, der kan læses") from None
    if "stop" in answer: raise Stop(WORDS.get(answer["stop"], "ukendt fejl på pc'en"))
    return answer


def secret_of(conf, item):
    """The password alone. The search is narrow, and its answer goes only into the filter."""
    bw = jq = None
    try:
        bw = subprocess.Popen([*conf.get("bw", ["bw"]), "list", "items", "--search", item, "--nointeraction"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        jq = subprocess.Popen(["jq", "-j", "--arg", "n", item, ONE], stdin=bw.stdout, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        bw.stdout.close()
        got = jq.communicate(timeout=120)[0]
        if bw.wait(30) != 0 or jq.returncode != 0: got = b""
    except (OSError, subprocess.SubprocessError): got = b""
    finally:
        for p in (bw, jq):
            if p and p.poll() is None: p.kill()
    # The program takes one line without control characters.
    if not got or any(c < 32 or c == 127 for c in got): raise Stop("koden kunne ikke hentes entydigt")
    return got


def tell(n, s): say(f"{n}: konto {s['account']}, læsekonto {yes(s['read_only'])}, uden sendeserver {yes(not s['sends'])}, uden fejl {yes(not s['problem'])}, mails {s['messages']}, mangler {s['wanted']}, sprunget over {s['skipped']}, venter på at blive sendt {s['outbox']}")


def is_safe(s): return s["read_only"] and not s["sends"] and s["outbox"] == 0


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["add"], ["screens"]):
        say("brug: add.py LISTE.json [add|screens]")
        return 64
    conf = json.loads(pathlib.Path(sys.argv[1]).read_text("utf-8"))
    if sys.argv[2:] == ["screens"]:
        r = there(conf, {"what": "screens"}, most=300)
        if not r["aware"] or not r["screens"]: raise Stop("skærmene kan ikke ses i ejerens session")
        for n, s in enumerate(r["screens"], 1): say(f"skærm {n}{' (primær)' if s['main'] else ''}: {s['wide']} x {s['high']} punkter, {s['percent']} %")
        say("bygger på: GetDpiForMonitor og GetMonitorInfo i ejerens egen session")
        say(f"gemt i registret: {r['saved'] if r['saved'] is not None else 'intet'} % ved sidste login (AppliedDPI), skærme med egen indstilling (PerMonitorSettings): {r['own'] if r['own'] is not None else 'ingen'}")
        return 0
    list = conf["accounts"]
    if len({a["address"].lower() for a in list}) != len(list) or not all(a["url"].startswith(("imaps://", "imap://127.0.0.1:")) and "@" in a["address"] for a in list): raise Stop("listen er ikke i orden")
    now = there(conf, {"what": "look", "accounts": [{"address": a["address"]} for a in list]})
    say(f"version {VERSION}: {yes(now['version'] == VERSION)}")
    say(f"fri hukommelse: {now['free'] / 1e9:.1f} GB, nok: {yes(now['free'] >= ROOM)}")
    say(f"konti før: {now['accounts']}, af listens {len(list)} findes {sum(x is not None for x in now['there'])}")
    for n, s in enumerate(now["there"], 1):
        if s: tell(n, s)
    if any(s and not is_safe(s) for s in now["there"]): raise Stop("en konto på listen findes og er ikke en ren læsekonto. Intet er ændret")
    if now["version"] != VERSION: raise Stop("en anden version. Intet er ændret")
    if len(sys.argv) == 2: return 0
    if now["free"] < ROOM: raise Stop("for lidt fri hukommelse. Intet er ændret")
    count, added = now["accounts"], 0
    for n, (a, s) in enumerate(zip(list, now["there"]), 1):
        if s:
            say(f"{n}: findes, springes over")
            continue
        r = there(conf, {"what": "add", "address": a["address"], "url": a["url"], "room": ROOM}, secret_of(conf, a["item"]), 300)
        if r["code"] != 0:
            say(f"{n}: oprettet NEJ ({WORDS.get(r['why'], 'andet')}). Konti nu: {r['accounts']}, en halv konto står tilbage: {'JA' if r['is'] else 'nej'}")
            raise Stop("kontoen blev ikke oprettet")
        s = r["is"]
        if not s or s["account"] != r["account"] or not is_safe(s) or r["accounts"] != count + 1 or r["before"] != count: raise Stop(f"{n}: kontoen er ikke, som den skal være. Konti nu: {r['accounts']}")
        count, added = count + 1, added + 1
        say(f"{n}: oprettet ja, som konto {s['account']}, samme vindue åbent {yes(r['same_window'])}")
        # All its mail comes before the next one is begun, so that never more than one large mailbox is fetched at a time.
        end, wrong = time.monotonic() + conf.get("wait", WAIT), 0
        while True:
            q = there(conf, {"what": "state", "account": s["account"]})
            if not q["is"] or not is_safe(q["is"]): raise Stop(f"{n}: kontoen er ikke, som den skal være")
            wrong = wrong + 1 if q["is"]["problem"] else 0
            if q["is"]["synced"] and not wrong: break
            # A server can be away for a moment, and then the program goes on by itself.
            if wrong >= 6 or time.monotonic() > end:
                tell(n, q["is"])
                raise Stop(f"{n}: kontoen er der, men har ikke al sin post endnu")
            time.sleep(conf.get("pause", 10))
        tell(n, q["is"])
        if q["free"] < ROOM and n < len(list): raise Stop("for lidt fri hukommelse til den næste")
    say(f"konti efter: {count}, oprettet nu: {added}")
    return 0


try: sys.exit(main())
except Stop as e:
    say(f"STOP: {e}")
    sys.exit(1)
except Exception as e:
    say(f"STOP: {type(e).__name__}")
    sys.exit(1)

#!/usr/bin/env python3
# Adds accounts that only read to a Blood Mail that is open on another computer, one at a time.
#
#     python3 -I add.py LIST.json          only looks: memory, version, how many accounts there are, and which of these. No password is fetched
#     python3 -I add.py LIST.json first    adds only the one that has "first": true, waits for its mail, and stops there
#     python3 -I add.py LIST.json add      adds the others that are missing, one at a time, and stops at the first mistake. The first one must be there and well
#
# It ends with 0 when all went well, 1 when it stopped and has added nothing, 2 when it stopped after it had added one or more, 3 when it is not
# known whether the last one was added (look without `add`), and 64 when it was started wrongly. It can always be started again.
#
# LIST.json: {"ssh": ["ssh", ..., "HOST"], "python": "python", "bw": ["bw"], "accounts": [{"address": "", "url": "imaps://HOST:993", "item": "the whole name in Bitwarden", "first": true for one}],
#   "windows": [["2026-12-30T10:15", "2026-12-30T10:50", "2026-12-30T11:00"]]}: an account is only begun between the first two times, in Danish time,
# and at the third one nothing is asked of the other computer any more. Without them nothing is added.
#
# The password goes from Bitwarden through pipes to the program there. Only that one field leaves the filter. Nothing is written but yes and no,
# numbers and fixed words: what `bw`, `ssh` or the program says when something is wrong is thrown away. pc.py lies beside this file.
import datetime, json, pathlib, subprocess, sys, time, zoneinfo

ROOM = 4_000_000_000  # bytes of memory that must be free there before each account and while its mail comes
VERSIONS = ("0.1.7", "0.1.8")
WAIT = 45 * 60  # seconds for one account to have all its mail
PART = pathlib.Path(__file__).resolve().with_name("pc.py")
# One item with exactly this name, or more with the same password. Anything else gives nothing.
ONE = '[.[] | select(.name == $n) | .login.password | select(type == "string" and length > 0)] | unique | if length == 1 then .[0] else empty end'
WORDS = {"there": "kontoen findes", "password": "serveren tager ikke koden", "key": "nøglen til koderne kan ikke åbnes", "server": "serveren svarer ikke", "certificate": "serverens certifikat", "time": "det tog for lang tid", "other": "andet",
         "shown": "vinduet kan ikke ses", "memory": "for lidt fri hukommelse", "the window does not run": "programmet er ikke åbent", "version": "versionen kan ikke ses", "an update has begun": "en opdatering er i gang", "the program does not answer": "programmet svarer ikke",
         "the owner's session does not answer": "ejerens session svarer ikke", "nothing can be started in the owner's session": "der kan ikke startes noget i ejerens session"}


class Stop(Exception): pass


class Unsure(Stop): pass


made = 0  # accounts that were added now


def say(text): print(text, flush=True)
def yes(x): return "ja" if x else "NEJ"
def clock(): return datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Copenhagen")).replace(tzinfo=None)


def time_for_one(conf):
    """When everything has to be over, if an account may be begun now."""
    for a in conf.get("windows", []):
        begin, last, done = map(datetime.datetime.fromisoformat, a)
        if begin <= clock() < last < done: return done
    raise Stop("uden for det aftalte tidsrum, så der begyndes ikke på en konto")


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


def sum_up(conf, list):
    """What it ended with. A mistake here changes nothing about the accounts."""
    now = there(conf, {"what": "look", "accounts": [{"address": a["address"]} for a in list]})
    try: seen = there(conf, {"what": "shown", "names": [a["address"] for a in list]}, most=300)["shown"]
    except Stop: seen = None
    for n, s in enumerate(now["there"], 1): say(f"{n}: oprettet {yes(s)}, vises i vinduet uden genstart {'ikke set' if seen is None else yes(seen[n - 1])}")
    return now["accounts"]


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["first"], ["add"]):
        say("brug: add.py LISTE.json [first|add]")
        return 64
    conf = json.loads(pathlib.Path(sys.argv[1]).read_text("utf-8"))
    list = conf["accounts"]
    if sys.argv[2:]: time_for_one(conf)
    if len({a["address"].lower() for a in list}) != len(list) or not all(a["url"].startswith(("imaps://", "imap://127.0.0.1:")) and "@" in a["address"] for a in list): raise Stop("listen er ikke i orden")
    now = there(conf, {"what": "look", "accounts": [{"address": a["address"]} for a in list]})
    say(f"version {' eller '.join(VERSIONS)}: {yes(now['version'] in VERSIONS)}")
    say(f"fri hukommelse: {now['free'] / 1e9:.1f} GB, nok: {yes(now['free'] >= ROOM)}, Backblaze i gang: {'ja' if now['backup'] else 'nej'}")
    say(f"konti før: {now['accounts']}, af listens {len(list)} findes {sum(x is not None for x in now['there'])}")
    before = now["accounts"]
    for n, s in enumerate(now["there"], 1):
        if s: tell(n, s)
    if any(s and not is_safe(s) for s in now["there"]): raise Stop("en konto på listen findes og er ikke en ren læsekonto. Intet er ændret")
    if now["version"] not in VERSIONS: raise Stop("en anden version. Intet er ændret")
    if len(sys.argv) == 2: return 0
    lead = [n for n, a in enumerate(list) if a.get("first") is True]
    if len(lead) != 1: raise Stop("listen siger ikke, hvilken der er den første")
    alone, one = sys.argv[2] == "first", now["there"][lead[0]]
    if not alone and not (one and one["synced"] and not one["problem"]): raise Stop("den første konto er ikke oprettet og hentet færdigt endnu. Intet er ændret")
    if now["free"] < ROOM: raise Stop("for lidt fri hukommelse. Intet er ændret")
    global made
    count = now["accounts"]
    for n, (a, s) in enumerate(zip(list, now["there"]), 1):
        if alone and n - 1 != lead[0]: continue
        if s:
            say(f"{n}: findes, springes over")
            continue
        done = time_for_one(conf)
        if there(conf, {"what": "look", "accounts": []})["free"] < ROOM: raise Stop("for lidt fri hukommelse til den næste konto")
        secret = secret_of(conf, a["item"])
        try: r = there(conf, {"what": "add", "address": a["address"], "url": a["url"], "room": ROOM}, secret, 300)
        except Stop as e: raise Unsure(f"{n}: {e}") from None
        finally: del secret
        if r["code"] != 0:
            say(f"{n}: oprettet NEJ ({WORDS.get(r['why'], 'andet')}). Konti nu: {r['accounts']}, en halv konto står tilbage: {'JA' if r['is'] else 'nej'}")
            raise (Unsure if r["is"] or r["accounts"] != count else Stop)("kontoen blev ikke oprettet")
        s = r["is"]
        if not s or s["account"] != r["account"] or not is_safe(s) or r["accounts"] != count + 1 or r["before"] != count: raise Unsure(f"{n}: kontoen er ikke, som den skal være. Konti nu: {r['accounts']}")
        count, made = count + 1, made + 1
        say(f"{n}: oprettet ja, som konto {s['account']}, samme vindue åbent {yes(r['same_window'])}")
        # All its mail comes before the next one is begun, so that never more than one large mailbox is fetched at a time.
        end, wrong = time.monotonic() + conf.get("wait", WAIT), 0
        while True:
            q = there(conf, {"what": "state", "account": s["account"]})
            if not q["is"] or not is_safe(q["is"]): raise Stop(f"{n}: kontoen er ikke, som den skal være")
            if q["free"] < ROOM: raise Stop(f"{n}: kontoen er der og henter videre af sig selv, men der er under 4 GB fri hukommelse")
            if clock() >= done: raise Stop(f"{n}: kontoen er der og henter videre af sig selv, men tiden er gået")
            wrong = wrong + 1 if q["is"]["problem"] else 0
            if q["is"]["synced"] and not wrong: break
            # A server can be away for a moment, and then the program goes on by itself.
            if wrong >= 6 or time.monotonic() > end:
                tell(n, q["is"])
                raise Stop(f"{n}: kontoen er der, men har ikke al sin post endnu")
            time.sleep(conf.get("pause", 10))
        tell(n, q["is"])
    after = sum_up(conf, list)
    say(f"konti før: {before}, konti efter: {after}, oprettet nu: {made}")
    if after != count: raise Stop("antallet passer ikke")
    return 0


try: sys.exit(main())
except Stop as e:
    say(f"STOP: {e}. Oprettet nu: {made}")
    sys.exit(3 if type(e) is Unsure else 2 if made else 1)
except Exception as e:
    say(f"STOP: {type(e).__name__}. Oprettet nu: {made}")
    sys.exit(2 if made else 1)

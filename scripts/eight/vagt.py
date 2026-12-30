#!/usr/bin/env python3
# vagt.py VAGT.json: venter, til Blood Mail er klar på pc'en, og opretter så de otte konti med opret.py, én pr. kald, den første alene først.
# Startes af start-vagt.sh. Nøglen til Bitwarden er kun i miljøet for denne proces og opret.py. Alt, der skrives, er antal, tal og faste ord.
#
# En kode sendes højst én gang: nummeret noteres i `forsoegt`, FØR opret.py kaldes, og tages kun ud igen, når opret.py standsede, før koden blev
# hentet, eller pc'en afviste på grund af hukommelse, før koden kom videre. Alt andet end et helt ja standser for altid, også efter en ny start.
import datetime, json, os, pathlib, re, subprocess, sys, threading, time, zoneinfo

HERE = pathlib.Path(__file__).resolve().parent
ROOM = 4_000_000_000
VERSIONS = ("0.1.7", "0.1.8")
# Kun disse grunde giver opret.py, før den henter en kode, når den ender med 1.
BEFORE = ("programmet er ikke åbent", "for lidt fri hukommelse", "programmet svarer ikke", "en opdatering er i gang", "pc'en svarede ikke i tide", "pc'en gav intet svar", "uden for det aftalte tidsrum", "en anden version", "versionen kan ikke ses")
said = None


class Final(Exception): pass


def clock(): return datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Copenhagen")).replace(tzinfo=None)


def say(text):
    """Det samme skrives ikke igen, før noget er anderledes."""
    global said
    if text != said: print(f"{clock():%H.%M.%S} {text}", flush=True)
    said = text


def times(path, shut):
    """Tidsrummet nu, eller None. En linje: begynd, sidste nye konto, helt slut. `shut` (11.00-11.20) er altid spærret, uanset hvad der står i filen."""
    now = clock()
    shut = [tuple(map(datetime.time.fromisoformat, x)) for x in shut]
    if any(x <= now.time() < y for x, y in shut): return None
    for line in path.read_text("utf-8").splitlines():
        words = line.split("#")[0].split()
        if len(words) != 3: continue
        a, b, c = map(datetime.datetime.fromisoformat, words)
        # Heller ikke hentningen, der ventes på, må række ind i det spærrede.
        if a.date() != c.date() or any(a < datetime.datetime.combine(a.date(), y) and c > datetime.datetime.combine(a.date(), x) for x, y in shut): continue
        if a <= now < b < c: return words
    return None


def ask_pc(conf, list):
    code = (HERE / "pc.py").read_text("utf-8")
    assert code.endswith("\nbegin()\n")
    code = (code[:-len("begin()\n")] + (HERE / "se.py").read_text("utf-8") + "\n\nbegin()\n").encode()
    line = [*conf["ssh"], conf.get("python", "python"), "-I", "-X", "utf8", "-c", '"import sys;f=sys.stdin.buffer;exec(compile(f.read(int(f.readline())),\'pc\',\'exec\'))"']
    ask = {"what": "ready", "room": ROOM, "accounts": [{"address": a["address"]} for a in list]}
    try:
        r = subprocess.run(line, input=b"%d\n" % len(code) + code + json.dumps(ask).encode() + b"\n", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=400)
        r = json.loads(r.stdout.strip().split(b"\n")[-1])
    except (OSError, subprocess.SubprocessError, ValueError): return "pc'en svarer ikke"
    if "stop" in r: return "programmet er ikke åbent" if r["stop"] == "the window does not run" else "programmet kan ikke ses"
    if r["version"] not in VERSIONS: return "en anden version"
    if r["open"] < 120: return "programmet har ikke været åbent i to minutter"
    if r["free"] < ROOM: return "under 4 GB fri hukommelse"
    if not r["quiet"]: return "der skrives måske i programmet"
    return r


def unlocked(conf):
    try: r = subprocess.run([*conf.get("bw", ["bw"]), "status", "--nointeraction"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=90)
    except (OSError, subprocess.SubprocessError): return False
    return re.search(rb'"status"\s*:\s*"unlocked"', r.stdout) is not None


class Lock:
    """Den fælles lås med skiftet til en ny version. Den slippes af systemet selv, hvis denne proces dør."""
    def __init__(self, v): self.v, self.f = v, None

    def __enter__(self):
        if self.v["laas"] is None and sys.platform == "win32": return True  # kun i prøven på Windows, som ikke har flock
        import fcntl
        self.f = open(self.v["laas"], "a")
        try: fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: return False
        for unit in self.v["enheder"]:
            r = subprocess.run(["systemctl", "--user", "is-active", unit], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30)
            if r.stdout.strip() != b"inactive": return False
        return True

    def __exit__(self, *a):
        if self.f: self.f.close()


def note(path, tried):
    half = path.with_suffix(".halv")
    with open(half, "w") as f:
        json.dump(sorted(tried), f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(half, path)


def add(conf, list, n, window, stop):
    """Ét kald af opret.py for konto n. Giver udgangen og det, den skrev."""
    f = HERE / "log" / "liste-nu.json"
    f.write_text(json.dumps({**conf, "wait": conf.get("wait", 300), "windows": [window], "accounts": [{**a, "first": i == n} for i, a in enumerate(list, 1)]}), "utf-8")
    p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", str(HERE / "opret.py"), str(f), "first"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out, made = [], threading.Event()

    def stopper():
        # Kun når kontoen er lavet, og der blot ventes på dens post.
        while p.poll() is None:
            if made.is_set() and stop.exists(): p.terminate()
            time.sleep(2)

    threading.Thread(target=stopper, daemon=True).start()
    for b in p.stdout:
        t = b.decode("utf-8", "replace").rstrip()
        out.append(t)
        print("    " + t, flush=True)
        if t.startswith(f"{n}: oprettet ja, som konto"): made.set()
    return p.wait(), out, made.is_set()


def watch(v, conf, total):
    list, stop, ledger = conf["accounts"], pathlib.Path(v["stop"]), HERE / "log" / "forsoegt.json"
    lead = [n for n, a in enumerate(list, 1) if a.get("first") is True]
    if len(lead) != 1: raise Final("listen siger ikke, hvilken der er den første")
    tried = set(json.loads(ledger.read_text())) if ledger.exists() else set()
    end = datetime.datetime.fromisoformat(v["slut"])
    while True:
        if stop.exists(): raise Final("STOP-filen er lagt")
        if clock() >= end: raise Final("dagens tid er gået")
        window = times(pathlib.Path(v["tider"]), v["spaerret"])
        why = "uden for tidsrummet"
        if window:
            with Lock(v) as free:
                why = step(v, conf, list, lead[0], tried, ledger, window, stop, total) if free else "pc'en er optaget af skiftet til en ny version"
        if why == "færdig": return
        if why:
            say(f"venter: {why}")
            time.sleep(v["pause"])


def step(v, conf, list, lead, tried, ledger, window, stop, total):
    """Højst én konto. Giver, hvorfor der skal ventes, eller intet, når det kan gå videre."""
    r = ask_pc(conf, list)
    if type(r) is str: return r
    there = {n: s for n, s in enumerate(r["there"], 1) if s}
    total.setdefault("før", r["accounts"])
    total.update({"efter": r["accounts"], "af de otte": len(there), "GB": round(r["free"] / 1e9, 1)})
    if any(not s["read_only"] or s["sends"] or s["outbox"] for s in there.values()): raise Final("en konto er ikke en ren læsekonto")
    if tried - set(there): raise Final("en kode er brugt uden en konto, og den prøves ikke igen")
    if any(s["problem"] or not s["synced"] for s in there.values()): return "en konto henter stadig eller har en fejl"
    missing = [n for n in (lead, *range(1, len(list) + 1)) if n not in there]
    if not missing: return "færdig"
    if not unlocked(conf): raise Final("Bitwarden er ikke åben mere")
    n = missing[0]
    if stop.exists() or not times(pathlib.Path(v["tider"]), v["spaerret"]): return "uden for tidsrummet"
    tried.add(n)
    note(ledger, tried)
    if v.get("brugslog"):
        with open(os.path.expanduser(v["brugslog"]), "a") as f: f.write(f"{clock():%F %T} blood-mail mads-pc: go e7172, opretter konto {n} af {len(list)} med opret.py first\n")
    code, out, made = add(conf, list, n, window, stop)
    last = out[-1] if out else ""
    total["vist"] = sum("vises i vinduet uden genstart ja" in t for t in out) if any("vises i vinduet" in t for t in out) else total.get("vist", "ikke set")
    if code == 0 or made: return None
    if code == 1 and any(last.startswith(f"STOP: {t}") for t in BEFORE) or code == 3 and last.startswith(f"STOP: {n}: for lidt fri hukommelse"):
        tried.discard(n)
        note(ledger, tried)
        return "ikke klar alligevel"
    raise Final(f"konto {n} blev ikke oprettet (udgang {code})")


def main():
    v = json.loads(pathlib.Path(sys.argv[1]).read_text("utf-8"))
    for k in ("stop", "tider", "liste", "laas"):
        if v[k]: v[k] = str(HERE / v[k])
    conf, total, code, why = json.loads(pathlib.Path(v["liste"]).read_text("utf-8")), {}, 1, ""
    try:
        watch(v, conf, total)
        code, why = 0, "alle otte er der"
    except Final as e: why = str(e)
    except Exception as e: code, why = 9, f"fejl i vagten: {type(e).__name__}"
    line = f"SLUT {clock():%F %H.%M.%S}: udgang {code} ({why}). Konti før {total.get('før', 'ikke målt')}, efter {total.get('efter', 'ikke målt')}, af de otte {total.get('af de otte', 'ikke målt')}, vist i vinduet {total.get('vist', 'ikke set')}, fri hukommelse {total.get('GB', 'ikke målt')} GB"
    (HERE / "log" / "resultat.txt").write_text(line + "\n", "utf-8")
    print(line, flush=True)
    return code


sys.exit(main())

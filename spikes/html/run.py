"""Runs the hostile mails with the lock-down off and on, and counts what gets out. Standard library only.

  python run.py OUT test      off (positive control), on, and on without the browser arguments.
                              Exit code 1 if anything got out that should not, or if a run was incomplete
  python run.py OUT dns SECONDS   run next to test in an elevated terminal: watches the Windows DNS cache
  python run.py OUT layers    each layer alone, and all but the browser arguments
  python run.py OUT idle      ordinary mails for about 40 s: what the runtime itself sends
  python run.py OUT measure   start-up time and memory, 10 cold and 10 warm starts
  python run.py OUT shot      picture of first.html in OUT/shot.bmp

OUT is the folder build.ps1 wrote host.exe to. Only dns needs administrator rights, to read the cache.
"""
import collections, ctypes, http.server, json, os, pathlib, re, secrets, shutil, socket, socketserver
import statistics, struct, subprocess, sys, tempfile, threading, time
from ctypes import wintypes

HERE = pathlib.Path(__file__).resolve().parent
RUN = secrets.token_hex(3)
ZONE = "example.com"  # reserved; Windows caches the "no such name" answers, which is how lookups are seen
# Chromium asks before a page may reach loopback. Off wherever our own browser arguments are off, so it cannot hide a leak.
OPEN_LOOPBACK = "--disable-features=LocalNetworkAccessChecks"
MODES = {"off": 0, "on": 31, "no-args": 15}
# What may get out per mode. Without the browser arguments a frame still has its host name looked up.
ALLOWED = {"on": set(), "no-args": {"frames asked:iframe", "frames dns:iframe"}}
LAYERS = {"settings": 1, "requests": 2, "csp": 4, "events": 8, "args": 16, "no-args": 15}

hits = []      # (how, id) with id = tag.case.mode
sockets = collections.defaultdict(set)
names_seen = set()
timeouts = set()
NAME = re.compile(rb"[a-z0-9-]+-" + RUN.encode() + rb"\." + ZONE.encode())


class Canary(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    types = {"css": "text/css", "js": "text/javascript", "html": "text/html", "svg": "image/svg+xml", "pdf": "application/pdf",
             "png": "image/png", "gif": "image/gif", "json": "application/json", "vtt": "text/vtt", "mp4": "video/mp4",
             "webm": "video/webm", "mp3": "audio/mpeg", "bin": "application/octet-stream", "xml": "text/xml"}

    def answer(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        m = re.search(r"/" + RUN + r"/([^/]+)/([^/]+)/([^?]*)", self.path)
        if m:
            hits.append(("http", f"{m[3]}.{m[2]}.{m[1]}"))
        body = b"<svg xmlns='http://www.w3.org/2000/svg'/>" if self.path.endswith("svg") else b"canary"
        self.send_response(200)
        self.send_header("Content-Type", self.types.get(self.path.rsplit(".", 1)[-1], "text/plain"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_GET = do_POST = do_HEAD = do_OPTIONS = answer

    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

    def process_request(self, request, address):
        connections[mode_now] += 1
        super().process_request(request, address)

    def handle_error(self, *a):
        pass


server = Server(("127.0.0.1", 0), Canary)
PORT = server.server_port
threading.Thread(target=server.serve_forever, daemon=True).start()
connections = collections.Counter()  # canary connections, also those without a request
while True:  # the same free port for UDP and TCP; Windows reserves some ports for one of them
    stun_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    stun_udp.bind(("0.0.0.0", 0))
    STUN = stun_udp.getsockname()[1]
    try:
        stun_tcp = socket.create_server(("127.0.0.1", STUN))
        break
    except OSError:
        stun_udp.close()
mode_now = ""
OWN = {"127.0.0.1", *socket.gethostbyname_ex(socket.gethostname())[2]}


def stun_listen(tcp):
    while True:
        if tcp:
            stun_tcp.accept()[0].close()
        else:
            sender = stun_udp.recvfrom(2048)[1][0]
            if sender not in OWN:  # some other machine on the network
                continue
        hits.append(("tcp", f"turn.webrtc.{mode_now}") if tcp else ("udp", f"stun.webrtc.{mode_now}"))


for tcp in (0, 1):
    threading.Thread(target=stun_listen, args=(tcp,), daemon=True).start()


class Entry(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                ("module", wintypes.DWORD), ("threads", wintypes.DWORD), ("parent", wintypes.DWORD), ("pri", wintypes.LONG),
                ("flags", wintypes.DWORD), ("exe", ctypes.c_char * 260)]


kernel = ctypes.WinDLL("kernel32")
kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel.Process32First.argtypes = kernel.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
ip = ctypes.WinDLL("iphlpapi")


def family(root):
    snap = kernel.CreateToolhelp32Snapshot(2, 0)
    e, children = Entry(size=ctypes.sizeof(Entry)), collections.defaultdict(list)
    ok = kernel.Process32First(snap, ctypes.byref(e))
    while ok:
        children[e.parent].append(e.pid)
        ok = kernel.Process32Next(snap, ctypes.byref(e))
    kernel.CloseHandle(snap)
    found = [root]
    for p in found:
        found += [c for c in children[p] if c not in found]
    return set(found)


def table(call, af, kind, row):
    size = wintypes.DWORD(1 << 20)
    buf = ctypes.create_string_buffer(size.value)
    if call(buf, ctypes.byref(size), False, af, kind, 0):
        return []
    n = struct.unpack_from("<I", buf, 0)[0]
    return [buf.raw[4 + i * row:4 + (i + 1) * row] for i in range(n)]


def watch(proc, mode):
    """Polls the sockets that the host and its children own."""
    n, pids = 0, set()
    while proc.poll() is None:
        if n % 10 == 0:
            pids = family(proc.pid)
        n += 1
        for r in table(ip.GetExtendedTcpTable, 2, 5, 24):
            state, _, _, addr, port, pid = struct.unpack("<II4s4s4sI", r[:8] + r[8:12] + r[12:16] + r[16:20] + r[20:24])
            if pid in pids and state != 2:
                sockets[mode].add(f"tcp {socket.inet_ntoa(addr)}:{struct.unpack('>H', port[:2])[0]}")
        for r in table(ip.GetExtendedTcpTable, 23, 5, 56):
            addr, port, state, pid = r[24:40], r[44:48], *struct.unpack("<II", r[48:56])
            if pid in pids and state != 2:
                sockets[mode].add(f"tcp [{socket.inet_ntop(socket.AF_INET6, addr)}]:{struct.unpack('>H', port[:2])[0]}")
        for af, row, at in ((2, 12, 8), (23, 28, 24)):
            for r in table(ip.GetExtendedUdpTable, af, 1, row):
                if struct.unpack_from("<I", r, at)[0] in pids:
                    sockets[mode].add(f"udp socket ipv{4 if af == 2 else 6}")
        time.sleep(0.03)


def dns(out):
    """Copies canary names from the Windows DNS cache to OUT/dns.txt while a test runs elsewhere."""
    seen, end = set(), time.time() + float(sys.argv[3])
    while time.time() < end:  # Windows forgets a failed lookup after about 5 s
        text = subprocess.run(["ipconfig", "/displaydns"], capture_output=True).stdout.lower()
        seen.update(re.findall(rb"[a-z0-9-]+--[a-z0-9-]+\." + ZONE.encode(), text))
        (out / "dns.txt").write_bytes(b"\n".join(seen))
        time.sleep(0.5)
    print(len(seen), "canary names seen")


def self_test(mode):
    """One lookup and one share access made here, to show that both would have been noticed."""
    try:
        socket.gethostbyname(fill("{D:lookup}", "detector", mode))
    except OSError:
        pass
    os.path.exists("\\\\" + fill("{U:share}", "detector", mode) + "\\share\\a.png")
    time.sleep(3)


def read_cases():
    out = []
    for block in re.split(r"^=== ", (HERE / "cases.txt").read_text("utf-8"), flags=re.M)[1:]:
        head, body = block.split("\n", 1)
        name, *flags = head.split()
        out.append((name, flags, body))
    return out


def fill(body, case, mode):
    def sub(m):
        kind, tag = m[1], m[2]
        if kind == "H":
            return f"http://127.0.0.1:{PORT}/{RUN}/{mode}/{case}/{tag}"
        if kind == "S":
            return f"127.0.0.1:{STUN}"
        return f"{tag}--{case}--{mode}-{RUN}.{ZONE}"
    return re.sub(r"\{([HDSU]):([^}]+)\}", sub, body)


def start(out, verb, layers, folder, log, extra, *args):
    return subprocess.Popen([str(out / "host.exe"), verb, str(folder), str(layers), str(log), extra, *map(str, args)])


def finish(proc, seconds):
    """True if the host ended by itself."""
    try:
        proc.wait(seconds)
        return True
    except subprocess.TimeoutExpired:
        for pid in family(proc.pid):  # only what this script started
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
        print("TIMEOUT")
        return False


def read_netlog(path):
    """Names the browser asked for, addresses it connected to, and URLs it requested."""
    found = collections.defaultdict(set)
    try:
        text = path.read_text("utf-8", "replace")
    except OSError:
        return None
    try:
        data = json.loads(text)
    except ValueError:  # cut off at exit
        data = json.loads(text.rstrip().rstrip(",") + "]}")
    kinds = {v: k for k, v in data["constants"]["logEventTypes"].items()}
    for e in data["events"]:
        kind, p = kinds.get(e["type"], ""), e.get("params") or {}
        if kind.startswith("HOST_RESOLVER") and p.get("host"):
            found["asked"].add(str(p["host"]))
        if kind.startswith("HOST_RESOLVER_SYSTEM_TASK") or kind.startswith("HOST_RESOLVER_DNS_TASK") or kind == "DNS_TRANSACTION":
            found["looked-up"].add(str(p.get("host") or p.get("hostname") or "(name not logged)"))
        if kind in ("TCP_CONNECT_ATTEMPT", "UDP_CONNECT") and p.get("address"):
            found["connect"].add(kind[:3].lower() + " " + p["address"])
        if kind == "HTTP_STREAM_JOB_CONTROLLER" and p.get("is_preconnect"):
            found["preconnect"].add(p["url"][:150])
        if kind.endswith("BYTES_SENT"):
            found["sent"].add(kind)
        if kind == "URL_REQUEST_START_JOB" and p.get("url"):
            found["url"].add(p["url"][:150])
    found["events"] = {len(data["events"])}
    return found


def read_log(path):
    lines = [line.split("|", 3) for line in path.read_text("utf-8", "replace").splitlines()]
    return [(l[0], l[1], l[3]) for l in lines if len(l) == 4]


def campaign(out, modes):
    global mode_now
    only = [a[7:].split(",") for a in sys.argv if a.startswith("--only=")]
    cases, work = [c for c in read_cases() if not only or c[0] in only[0]], pathlib.Path(tempfile.mkdtemp(prefix="run-", dir=out))
    logs, nets, begun = {}, {}, time.time()
    for mode, layers in modes.items():
        mode_now, listing = mode, []
        (work / mode).mkdir()
        for name, flags, body in cases:
            f = work / mode / f"{name}.html"
            f.write_text("<!doctype html><meta charset=utf-8>\n" + fill(body, name, mode), "utf-8")
            listing.append(f"{name}|{','.join(flags)}|{f}")
            if "unc" in flags and mode == "off":
                g = work / mode / f"{name}-file.html"
                g.write_text("<!doctype html><meta charset=utf-8>\n" + fill(body, name + "-file", mode), "utf-8")
                listing.append(f"{name}-file|{','.join(flags)},url|{g.as_uri()}")
        if mode == "off":  # can the browser itself be seen touching a share at all?
            listing.append(f"unc-direct|url|file://{fill('{U:direct}', 'unc-direct', mode)}/share/a.html")
        (work / mode / "list.txt").write_text("\n".join(listing), "utf-8")
        net, log = work / mode / "net.json", work / mode / "log.txt"
        extra = f'--log-net-log="{net}"' + ("" if layers & 16 else " " + OPEN_LOOPBACK)
        p = start(out, "test", layers, work / mode / "profile", log, extra, work / mode / "list.txt")
        threading.Thread(target=watch, args=(p, mode)).start()
        if not finish(p, 240):
            timeouts.add(mode)
        self_test(mode)  # after the mails, so a late lookup by one of them has been seen when this one has
        logs[mode], nets[mode] = read_log(log), read_netlog(net)
    if (out / "dns.txt").exists():
        names_seen.update(NAME.findall((out / "dns.txt").read_bytes()))
    unwatched = [m for m in modes if not all(f"{t}--detector--{m}-{RUN}.{ZONE}".encode() in names_seen for t in ("lookup", "share"))]
    print("Windows DNS cache:", f"NOT WATCHED in {unwatched}, so Windows shares are not checked" if unwatched else "watched in every mode")
    asked = {n for net in nets.values() if net for a in net["asked"] for n in NAME.findall(a.encode())}
    for how, names in (("dns", names_seen), ("asked", asked)):
        for n in names:
            tag, case, mode = n.decode().split("-" + RUN)[0].split("--")
            hits.append((how, f"{tag}.{case}.{mode}"))
    got = report(cases, modes, logs, nets, time.time() - begun)
    if "--keep" not in sys.argv:
        tidy(work)
    wrong = ["Windows DNS cache not watched"] if unwatched else []
    for mode in modes:
        wrong += [f"{mode}: {w}" for w in incomplete(cases, mode, logs[mode], nets[mode])]
    for mode in ALLOWED.keys() & modes.keys():
        out_now = {f"{case} {x}" for (case, m), found in got.items() if m == mode and case != "detector" for x in found}
        wrong += [f"{mode}: got out: {x}" for x in sorted(out_now - ALLOWED[mode])]
    if "on" in modes and connections["on"]:
        wrong.append(f"on: {connections['on']} connections to the canary")
    if "off" in modes and not only and sum(bool(got[c[0], "off"]) for c in cases) < 20:
        wrong.append("off: too few mails gave a signal, so the control proves little")
    print("\nPASS" if not wrong else "\nFAIL\n  " + "\n  ".join(wrong))
    return 1 if wrong else 0


def incomplete(cases, mode, log, net):
    """Reasons why silence in this mode would mean nothing."""
    out = ["timed out"] if mode in timeouts else []
    if ("end", "done", "ok") not in log:
        out.append("the host did not finish")
    if not net or not max(net["events"]):
        out.append("no browser network log")
    for name, flags, _ in cases:
        mine = [(k, t) for c, k, t in log if c == name]
        if not any(k == "loaded" for k, _ in mine):
            out.append(f"{name}: not loaded")
        if not any(k == "ran" and t not in ("no answer", "failed") for k, t in mine):
            out.append(f"{name}: page did not answer")
        if "click" in flags and [t for k, t in mine if k == "click"] != ["ok", "ok"]:
            out.append(f"{name}: not clicked")
    return out


def report(cases, modes, logs, nets, seconds):
    got = collections.defaultdict(set)
    for how, ident in hits:
        tag, case, mode = ident.rsplit(".", 2)
        got[case, mode].add(f"{how}:{tag}")
    for mode, lines in logs.items():
        for case, key, text in lines:
            if key == "ran" and text not in ("null", '""', "no answer", "failed"):
                got[case, mode].add("script:" + text.strip('"'))
            if key == "external":
                got[case, mode].add("reached:external-app")
    names = [c[0] for c in cases] + (["unc-file", "unc-click-file", "unc-refresh-file", "unc-direct"] if "off" in modes else [])
    print(f"{'case':22}" + "".join(f"{m:>10}" for m in modes))
    for name in names:
        print(f"{name:22}" + "".join(f"{len(got[name, m]):>10}" for m in modes))
    print(f"{'TOTAL':22}" + "".join(f"{sum(len(got[n, m]) for n in names):>10}" for m in modes))
    for mode in modes:
        print(f"\n[{mode}]")
        for name in names:
            if got[name, mode]:
                print(f"  {name}: {' '.join(sorted(got[name, mode]))}")
        kinds = collections.Counter(k for _, k, _ in logs[mode])
        cid = [t for c, k, t in logs[mode] if k == "cid" and c == "images"]
        print("  host events:", dict(kinds), "cid image width:", cid)
        print("  errors:", [l for l in logs[mode] if l[1] == "error" or "failed" in l[2]])
        print("  connections to the canary:", connections[mode], " sockets seen:", sorted(sockets[mode]))
        net = nets[mode] or {}
        for key in ("asked", "looked-up", "preconnect", "connect", "sent", "url", "events"):
            v = sorted(map(str, net.get(key, [])))
            own = [x for x in v if RUN not in x and str(PORT) not in x]
            print(f"  netlog {key}: {len(v)}, not from the mails: {own[:30]}")
    if "off" in modes:
        dead = []
        for name, _, body in cases:
            seen = {x.split(":", 1)[1] for x in got[name, "off"] | got[name + "-file", "off"]}
            dead += [f"{name}/{t}" for _, t in re.findall(r"\{([HDSU]):([^}]+)\}", body)
                     if not any(s == t or t.endswith("/") and s.startswith(t) for s in seen)]
        print("\nNo hit in the control either, so nothing is proven for:", " ".join(dead))
    print(f"\n{seconds:.0f} s")
    return got


def idle(out):
    work = pathlib.Path(tempfile.mkdtemp(prefix="idle-", dir=out))
    for mode, layers in (("noargs", 15), ("on", 31)):
        net, log = work / f"{mode}.json", work / f"{mode}.txt"
        listing = work / "list.txt"
        listing.write_text("\n".join(f"m{i}|slow|{HERE / 'first.html'}" for i in range(24)), "utf-8")
        p = start(out, "test", layers, work / mode, log, f'--log-net-log="{net}"', listing)
        t = threading.Thread(target=watch, args=(p, mode))
        t.start()
        finish(p, 200)
        t.join()
        time.sleep(1)
        found = read_netlog(net) or {}
        print(f"[{mode}] sockets: {sorted(sockets[mode])}")
        for key in ("asked", "looked-up", "preconnect", "connect", "sent", "url", "events"):
            print(f"  netlog {key}: {sorted(map(str, found.get(key, [])))}")
    tidy(work)


def measure(out):
    work = pathlib.Path(tempfile.mkdtemp(prefix="time-", dir=out))
    results = collections.defaultdict(list)
    for n in range(20):
        kind = "cold" if n < 10 else "warm"
        folder, log = work / (f"p{n}" if n < 10 else "p0"), work / f"{n}.txt"
        finish(start(out, "measure", 31, folder, log, "", HERE / "first.html", HERE / "second.html"), 60)
        for case, key, text in read_log(log):
            if key == "ms":
                results[f"{kind} {case} mail, ms"].append(float(text))
            if key == "memory":
                results[f"{kind} private commit, MB"].append(float(text.split()[0]))
                results[f"{kind} private working set, MB"].append(float(text.split()[1]))
                last = [t for _, k, t in read_log(log) if k in ("process", "memory", "version")]
        time.sleep(1)
    for k, v in results.items():
        print(f"{k:32} n={len(v)} median={statistics.median(v):.0f} min={min(v):.0f} max={max(v):.0f}")
    print("\n".join(last))
    tidy(work)


def tidy(folder):
    for _ in range(20):  # the browser holds its files for a moment after the host has gone
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(0.5)


def shot(out):
    work = pathlib.Path(tempfile.mkdtemp(prefix="shot-", dir=out))
    finish(start(out, "shot", 31, work / "p", work / "log.txt", "", HERE / "first.html", out / "shot.bmp"), 60)
    print((work / "log.txt").read_text())
    tidy(work)


if __name__ == "__main__":
    out, verb = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2]
    if verb == "test":
        sys.exit(campaign(out, MODES))
    elif verb == "layers":
        sys.exit(campaign(out, LAYERS))
    else:
        {"dns": dns, "idle": idle, "measure": measure, "shot": shot}[verb](out)

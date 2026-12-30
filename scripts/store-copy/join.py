# Writes what is run on the computer, from swap.py and copy.py as they are. It stops when one of them is not the one that this was made for.
#     python join.py same > same-joined.py           swap.py, with same.py in the place of its own `main`
#     python join.py copy VERSION > copy-joined.py   copy.py for a program that was put there by hand, and with the room that this change needs
import hashlib, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
SUMS = {"swap.py": "0b639c76ecd7a1782236e4aed2ca7e8c19627e48ebb48c3f7dd2977e025bb123", "copy.py": "8374d31effb770afaaea81fca1089c400d2204512f5c97d9bc5930cc3b94ef86"}


def text_of(name):
    raw = (HERE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SUMS[name]: sys.exit(f"{name} is not the one that was meant")
    return raw.decode("utf-8")


def change(text, *pairs):
    for a, b in pairs:
        if text.count(a) != 1: sys.exit("a line to change is not there once")
        text = text.replace(a, b)
    return text


def same():
    swap, end = text_of("swap.py"), "\ntry: code = main()\n"
    at = swap.index(end)
    return "# Made by join.py from swap.py and same.py. What it does is said at `Puts another version` below.\n" + swap[:at] + "\n" + (HERE / "same.py").read_text("utf-8") + swap[at:]


def copy(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version): sys.exit("that is not a version")
    return "# Made by join.py from copy.py, for a change that only needs room for the copy.\n" + change(
        text_of("copy.py"),
        ("import datetime, hashlib, os,", "import datetime, hashlib, json, os,"),
        ('    try: lines = (VERSIONS / "state")', '''    if not (VERSIONS / "state").exists():
        # It was put there by hand, and has taken no version by itself.
        path = VERSIONS.parent / "mail.exe"
        try: r = subprocess.run([str(path), "version", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError): raise Stop("the program does not say which version it is") from None
        if r.returncode != 0: raise Stop("the program does not say which version it is")
        say("version", re.fullmatch(r"[0-9.]+", json.loads(r.stdout)["version"]).group())
        return path
    try: lines = (VERSIONS / "state")'''),
        ("SPARE = 17_000_000_000  # bytes that stay free, on top of what the next version asks for", "SPARE = 20 << 30  # bytes that stay free"),
        ("    # Two copies while it is tried, and then all that the next version asks for, and still room to spare.\n    needs = size * 2 + (size * 2 + size // 5 + 67_108_864) + SPARE", "    # Two copies while it is tried. The change itself does not write in the store.\n    needs = size * 2 + SPARE"),
        ("left, needs = shutil.disk_usage(STORE.parent).free, size * 2 + size // 5 + 67_108_864 + SPARE", "left, needs = shutil.disk_usage(STORE.parent).free, SPARE"),
        ("before-0.1.6-", f"before-{version}-"),
    )


made = same() if sys.argv[1:] == ["same"] else copy(sys.argv[2]) if sys.argv[1:2] == ["copy"] and len(sys.argv) == 3 else sys.exit("say same, or copy VERSION")
sys.stdout.buffer.write(made.encode("utf-8"))

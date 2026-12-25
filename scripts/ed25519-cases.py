#!/usr/bin/env python3
"""Makes update/ed25519_cases_tests.blood: keys, messages and signatures, and whether each may be accepted.

Written from the text of RFC 8032, section 5.1, and not from any program. It is slow, not safe for real keys, and
only for tests. The examples of section 7.1 are read from the RFC itself:

    curl -sSo rfc8032.txt https://www.rfc-editor.org/rfc/rfc8032.txt
    scripts/ed25519-cases.py rfc8032.txt > update/ed25519_cases_tests.blood
"""
import hashlib
import re
import sys

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
ROOT = pow(2, (P - 1) // 4, P)


def add(a, b):
    (x1, y1), (x2, y2) = a, b
    t = D * x1 * x2 * y1 * y2 % P
    return ((x1 * y2 + x2 * y1) * pow(1 + t, P - 2, P) % P, (y1 * y2 + x1 * x2) * pow(1 - t, P - 2, P) % P)


def times(n, a):
    out = (0, 1)
    while n:
        if n & 1:
            out = add(out, a)
        a = add(a, a)
        n >>= 1
    return out


def x_of(y, sign):
    xx = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    x = pow(xx, (P + 3) // 8, P)
    if (x * x - xx) % P:
        x = x * ROOT % P
    if (x * x - xx) % P:
        return None
    return P - x if x % 2 != sign and x else x


B = (x_of(4 * pow(5, P - 2, P) % P, 0), 4 * pow(5, P - 2, P) % P)


def raw(y, sign):
    return (y | sign << 255).to_bytes(32, "little")


def enc(a):
    return raw(a[1], a[0] & 1)


def digest(*parts):
    return int.from_bytes(hashlib.sha512(b"".join(parts)).digest(), "little")


def secret(seed):
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    return (a & ((1 << 254) - 8)) | 1 << 254, h[32:]


def sign(seed, msg):
    a, prefix = secret(seed)
    key = enc(times(a, B))
    r = digest(prefix, msg) % L
    big = enc(times(r, B))
    s = (r + digest(big, key, msg) * a) % L
    return key, big + s.to_bytes(32, "little")


def point_of_order_8():
    y = 2
    while True:
        x = x_of(y, 0)
        if x is not None:
            t = times(L, (x, y))
            if times(4, t) != (0, 1):
                return t
        y += 1


def holds(key_point, key, msg, r_point, r, s):
    """The equation of the RFC without the factor 8."""
    return times(s, B) == add(r_point, times(digest(r, key, msg) % (8 * L), key_point))


cases = []


def case(what, key, msg, sig, good):
    cases.append((what, key.hex(), msg.hex(), sig.hex(), good))


def main():
    text = open(sys.argv[1], encoding="ascii").read()
    # Page breaks stand in the middle of the longest example.
    text = re.sub(r"\n+Josefsson & Liusvaara.*\n\f\n?RFC 8032.*\n", "\n", text)
    text = text[text.index("7.1.  Test Vectors for Ed25519\n", 9000) :]
    text = text[: text.index("7.2.  Test Vectors")]
    found = re.findall(
        r"-----TEST ([^\n]+)\n.*?SECRET KEY:\s+([0-9a-f\s]+?)\s+PUBLIC KEY:\s+([0-9a-f\s]+?)\s+"
        r"MESSAGE \(length (\d+) bytes?\):([0-9a-f\s]*?)\s+SIGNATURE:\s+([0-9a-f\s]+?)\s+(?=-----)",
        text,
        re.S,
    )
    assert len(found) == 5, len(found)
    signs = []
    for name, *rest in found:
        seed, key, size, msg, sig = ["".join(x.split()) for x in rest]
        seed, key, msg, sig = map(bytes.fromhex, (seed, key, msg, sig))
        assert len(msg) == int(size) and sign(seed, msg) == (key, sig), name
        case("RFC 8032 example " + name, key, msg, sig, True)
        signs.append((seed.hex(), msg.hex(), sig.hex()))
    for i in range(12):
        seed = hashlib.sha256(b"seed %d" % i).digest()
        msg = hashlib.sha512(b"message %d" % i).digest()[: i * 5]
        key, sig = sign(seed, msg)
        case(f"another key {i}", key, msg, sig, True)
        signs.append((seed.hex(), msg.hex(), sig.hex()))

    seed, msg = hashlib.sha256(b"wrong ways").digest(), b"a release"
    a, _ = secret(seed)
    point = times(a, B)
    key, sig = sign(seed, msg)
    r, s = sig[:32], int.from_bytes(sig[32:], "little")
    for n in range(1, 16):
        if s + n * L < 2**256:
            case(f"S and {n} L", key, msg, r + (s + n * L).to_bytes(32, "little"), False)
    # The identity as R, written in the right way and in the three wrong ones.
    for what, big, good in [
        ("R is the identity", raw(1, 0), True),
        ("R is the identity with a sign on x", raw(1, 1), False),
        ("R is the identity with y above p", raw(P + 1, 0), False),
        ("R is the identity with y above p and a sign", raw(P + 1, 1), False),
    ]:
        case(what, key, msg, big + (digest(big, key, msg) * a % L).to_bytes(32, "little"), good)
    for y in range(P, 2**255):
        case(f"R has y p + {y - P}", key, msg, raw(y, 0) + sig[32:], False)
        case(f"the key has y p + {y - P}", raw(y, 0), msg, sig, False)
    case("S is 0 and R is not", key, msg, r + bytes(32), False)
    for size in (0, 32, 63, 65, 96):
        case(f"a signature of {size} bytes", key, msg, (sig + sig)[:size], False)

    small = point_of_order_8()
    for n in range(1, 8):
        # R with a part of small order. The equation with the factor 8 holds, and the one without does not.
        k = digest(b"nonce %d" % n) % L
        big = enc(add(times(k, B), times(n, small)))
        case(f"R and {n} times a point of order 8", key, msg, big + ((k + digest(big, key, msg) * a) % L).to_bytes(32, "little"), False)
    for n in range(8):
        # Keys of small order, and ones with a small part. The message is chosen so that the equation holds, and a
        # check that does not look at the key would accept it.
        for what, bad, scalar in [("of small order", times(n, small), 0), ("with a part of small order", add(point, times(n, small)), a)]:
            if scalar and n == 0:
                continue
            wide, i = enc(bad), 0
            while True:
                text_ = b"message %d" % i
                k = digest(b"nonce", text_) % L
                big = enc(times(k, B))
                h = digest(big, wide, text_)
                if h % L % 8 == 0:
                    value = (k + h * scalar) % L
                    if times(value, B) == add(times(k, B), times(h % L, bad)):
                        break
                i += 1
            case(f"a key {what} {n}", wide, text_, big + value.to_bytes(32, "little"), False)

    print("namespace update\n")
    print("// Made by scripts/ed25519-cases.py. Do not edit.\n")
    print("/// What it is, the key, the message, the signature, and whether it is good.")
    print("priv fn cases() -> Vec<(str, str, str, str, bool)> { [")
    for what, *hexes, good in cases:
        print("    (" + ", ".join(f'"{x}"' for x in [what, *hexes]) + f", {str(good).lower()}),")
    print("] }\n")
    print("/// A secret key, a message, and the only signature that they make.")
    print("priv fn signs() -> Vec<(str, str, str)> { [")
    for x in signs:
        print("    (" + ", ".join(f'"{y}"' for y in x) + "),")
    print("] }")


if __name__ == "__main__":
    main()

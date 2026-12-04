"""Join payload slices transferred from a verified QuantConnect log and check length and checksum (the same polynomial
checksum computed in the page). Usage: python3 -m research.qcjoin <out.json> <length> <checksum> <slice files...>"""
import json
import sys


def ck(s):
    a = 7
    for c in s:
        a = (a * 31 + ord(c)) % 1000000007
    return a


def main(argv):
    out, n, c, parts = argv[0], int(argv[1]), int(argv[2]), argv[3:]
    raw = "".join(open(p, encoding="utf-8").read() for p in parts)
    if len(raw) != n or ck(raw) != c:
        raise SystemExit(f"MISMATCH: length {len(raw)} vs {n}, checksum {ck(raw)} vs {c}")
    obj = json.loads(raw)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
    print("OK", out, len(raw), c)


if __name__ == "__main__":
    main(sys.argv[1:])

#!/usr/bin/env python3
# Copyright (c) 2026 DCI. All rights reserved.
# Proprietary and confidential. Unauthorized use, copying or distribution
# is prohibited.
#
# Add (or withdraw) a Control2 firmware release on this update host: copies the
# MCUboot-signed image to c2/v1/fw/<ver>/, rewrites c2/v1/index.json with seq+1,
# signs it into index.json.sig (raw ECDSA-P256 r||s, the format fw_index.c checks)
# and regenerates index.html. Commit and push to publish.

import argparse
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import (decode_dss_signature,
                                                             encode_dss_signature)

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "c2" / "v1"
INDEX = BASE / "index.json"
MAX_RELEASES = 16  # CONFIG_CHAIR_FW_INDEX_MAX_RELEASES
MAX_BYTES = 8192   # CONFIG_CHAIR_FW_INDEX_MAX_BYTES
STATUSES = ("recommended", "permitted", "withdrawn")
VER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def default_key():
    d = os.environ.get("CHAIR_DEV_KEY_DIR") or str(Path.home() / ".config" / "dci-control2" / "keys")
    return str(Path(d) / "index-dev-priv.pem")


def ver_key(v):
    return tuple(int(x) for x in VER_RE.match(v).groups())


def check_ver(v):
    m = VER_RE.match(v)
    if not m:
        raise SystemExit(f"publish: version must be major.minor.patch: {v}")
    a, b, c = (int(x) for x in m.groups())
    if a > 255 or b > 255 or c > 65535:
        raise SystemExit(f"publish: version does not fit MCUboot u8.u8.u16: {v}")


def load_index():
    if INDEX.exists():
        return json.loads(INDEX.read_text())
    return {"schema": 1, "board": "control2", "seq": 0, "releases": []}


def prune(releases):
    """Drop the oldest withdrawn entries until the chair's limit is met."""
    while len(releases) > MAX_RELEASES:
        gone = [r for r in releases if r["status"] == "withdrawn"]
        if not gone:
            raise SystemExit(f"publish: more than {MAX_RELEASES} live releases; withdraw some")
        releases.remove(min(gone, key=lambda r: ver_key(r["ver"])))


def sign(key_path, data):
    with open(key_path, "rb") as f:
        key = serialization.load_pem_private_key(f.read(), password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey) or key.curve.name != "secp256r1":
        raise SystemExit(f"publish: {key_path} is not an ECDSA P-256 private key")
    r, s = decode_dss_signature(key.sign(data, ec.ECDSA(hashes.SHA256())))
    sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    # Self-check the raw form the chair verifies.
    key.public_key().verify(encode_dss_signature(int.from_bytes(sig[:32], "big"),
                                                 int.from_bytes(sig[32:], "big")),
                            data, ec.ECDSA(hashes.SHA256()))
    return sig


def write_html(index):
    rows = "\n".join(
        f'<tr><td>{html.escape(r["ver"])}</td><td>{html.escape(r["status"])}</td>'
        f'<td>{html.escape(r["date"])}</td><td>{r["size"]}</td>'
        f'<td><a href=".{html.escape(r["url"])}">{html.escape(r["url"].rsplit("/", 1)[-1])}</a></td>'
        f'<td><code>{html.escape(r["sha256"])}</code></td></tr>'
        for r in index["releases"])
    (ROOT / "index.html").write_text(
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<meta name=\"robots\" content=\"noindex\">\n"
        "<title>Control2 firmware</title>\n"
        "<style>body{font-family:system-ui,sans-serif;margin:2em;}"
        "table{border-collapse:collapse}td,th{border:1px solid #999;padding:4px 8px;text-align:left}"
        "code{font-size:85%}</style></head><body>\n"
        "<h1>DCI Control2 firmware</h1>\n"
        f"<p>Index seq {index['seq']}: <a href=\"./c2/v1/index.json\">index.json</a>, "
        "<a href=\"./c2/v1/index.json.sig\">index.json.sig</a>. "
        "Copyright (c) 2026 DCI. All rights reserved.</p>\n"
        "<table><tr><th>Version</th><th>Status</th><th>Date</th><th>Bytes</th>"
        "<th>Image</th><th>SHA-256</th></tr>\n" + rows + "\n</table>\n</body></html>\n",
        newline="\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", nargs="?", help="MCUboot-signed app image (zephyr.signed.bin)")
    ap.add_argument("--ver", required=True, help="release version, major.minor.patch")
    ap.add_argument("--status", choices=STATUSES, default="recommended")
    ap.add_argument("--epoch", type=int, default=1, help="MCUboot security counter of the image")
    ap.add_argument("--min-hw", type=int, default=0)
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--key", default=default_key(), help="index private key (PEM)")
    a = ap.parse_args()

    check_ver(a.ver)
    index = load_index()
    rel = {r["ver"]: r for r in index["releases"]}

    if a.image:
        name = f"c2-{a.ver}.bin"
        dest = BASE / "fw" / a.ver / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(a.image, dest)
        blob = dest.read_bytes()
        rel[a.ver] = {"ver": a.ver, "epoch": a.epoch, "status": a.status, "date": a.date,
                      "url": f"/c2/v1/fw/{a.ver}/{name}", "size": len(blob),
                      "sha256": hashlib.sha256(blob).hexdigest(), "min_hw": a.min_hw}
    elif a.ver in rel:
        rel[a.ver]["status"] = a.status  # status change only, e.g. --status withdrawn
    else:
        raise SystemExit(f"publish: {a.ver} is not in the index; give an image")

    releases = sorted(rel.values(), key=lambda r: ver_key(r["ver"]), reverse=True)
    prune(releases)
    index = {"schema": 1, "board": "control2", "seq": index["seq"] + 1, "releases": releases}

    data = json.dumps(index, separators=(",", ":")).encode()
    if len(data) > MAX_BYTES:
        raise SystemExit(f"publish: index is {len(data)} bytes, chair limit {MAX_BYTES}")
    BASE.mkdir(parents=True, exist_ok=True)
    INDEX.write_bytes(data)
    (BASE / "index.json.sig").write_bytes(sign(a.key, data))
    write_html(index)
    print(f"publish: seq {index['seq']}, {len(releases)} release(s); commit and push to go live")


if __name__ == "__main__":
    sys.exit(main())

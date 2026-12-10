<!--
Copyright (c) 2026 DCI. All rights reserved.
Proprietary and confidential. Unauthorized use, copying or distribution
is prohibited.
-->

# DCI chair firmware update host

GitHub Pages site the Control2 chair downloads firmware from. It holds only
signed release artifacts; the firmware source and the publishing tool are in
the private `Panometric/DCI_Control2_firmware` repo (`tools/release.py`; design:
architecture doc §13, "Versions, rollback and channels" and "Firmware version
index").

**This site is public.** Anything pushed here can be downloaded by anyone.
Only production-signed builds belong here once production keys exist; until
then it carries dev-signed test builds, wiped at the production cutover.
Bench builds (`EXTRAVERSION = dev`) are never published.

## Layout

| Path | What |
|---|---|
| `chair/index.json` (+ `.sig`) | Release channel: production releases |
| `chair/pilot/index.json` (+ `.sig`) | Pilot channel: `rc` builds plus releases, so a pilot chair can return |
| `chair/chair-X.Y.Z.bin` | MCUboot-signed app images, shared by both indexes; never replaced |
| `index.html` | Human listing, written by `release.py` |
| `c2/v1/` | Old test layout, kept until the chair's download code switches to `chair/` |
| `.nojekyll` | Serve files as-is (no Jekyll build) |

Each `index.json.sig` is the raw 64-byte ECDSA-P256 `r‖s` over SHA-256 of the
exact `index.json` bytes, made with the index key.

## Base URL

Release `url`s are absolute paths (`/chair/chair-4.0.1.bin`). The chair joins
them to its configured update base, not to the host root:

| Stage | Update base |
|---|---|
| Test (now) | `https://panometric.github.io/DCI_fw_updates` |
| DCI domain | `https://<host>` once the custom domain is live |

## Publishing

From the firmware repo, after a clean build of a committed `VERSION`:

```bash
python tools/release.py --dir <path to this checkout> publish build
git -C <path to this checkout> add -A
git -C <path to this checkout> commit -m "Publish 4.0.1-rc"
git -C <path to this checkout> push
```

`publish` reads the version, `EXTRAVERSION`, git SHA and signed image from the
build, refuses dirty builds and anything but a release or `rc`, puts a release
in both indexes and an `rc` build in pilot only, signs and verifies both.
Pages redeploys a minute or so after the push.

## Custom domain

1. DCI IT adds the DNS records in `DNS_SETUP.md`.
2. Repo Settings → Pages → Custom domain: enter the host, save (writes `CNAME`).
3. When the DNS check passes, tick **Enforce HTTPS**.

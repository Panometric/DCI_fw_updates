<!--
Copyright (c) 2026 DCI. All rights reserved.
Proprietary and confidential. Unauthorized use, copying or distribution
is prohibited.
-->

# DNS records for the firmware update host (for DCI IT)

The site is served by GitHub Pages. Pick a subdomain of a DCI domain, for
example `updates.<dci-domain>`, and add these records at DCI's DNS provider.
Replace `<host>` with the chosen name and `<dci-domain>` with its parent domain.

| Type | Name | Value | Why |
|---|---|---|---|
| CNAME | `<host>` | `panometric.github.io.` | Points the subdomain at GitHub Pages |
| TXT | `_github-pages-challenge-panometric.<dci-domain>` | *(value from GitHub, see below)* | Proves the domain is ours, so no other GitHub account can claim it |

Notes:

- Use a **subdomain** (CNAME). Do not point the bare domain (`<dci-domain>`)
  at GitHub; DCI's main website stays where it is.
- No wildcard records (`*.<dci-domain>`) toward GitHub.
- If the domain has CAA records, add `0 issue "letsencrypt.org"`, or GitHub
  cannot issue the HTTPS certificate.
- TTL: anything; 3600 s is fine.

## Getting the TXT value (Panometric)

GitHub → profile photo → Settings → Pages → **Add a domain** → enter
`<dci-domain>` → GitHub shows the exact TXT name and value. Send them to DCI
IT, wait for the record, then press **Verify**.

## After the records exist (Panometric)

1. `Panometric/DCI_fw_updates` → Settings → Pages → Custom domain: `<host>` → Save.
2. Wait for "DNS check successful" and the certificate (minutes to an hour).
3. Tick **Enforce HTTPS**.
4. Check: `curl -sI https://<host>/c2/v1/index.json` returns `200`.

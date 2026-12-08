# Licensing & build modes (operator note)

Foundation shipped by Plan 1 (design: `docs/superpowers/specs/2026-12-07-code-protection-licensing-design.md`).
This note is how the **owner** operates it. Enforcement (gating routes by mode, client activation) arrives in Plan 2.

## Build mode

`PAYTIENCE_MODE` selects the tier this process runs as:

- `full` (default) — the engine runs locally. This is the owner's **master** build.
- `client` — a thin build that will get decisions from the owner's server (wired in Plan 2).

`GET /api/system/mode` reports `{"mode": ..., "licensed": <bool>}` (read-only, no secret exposed).

## License signing keypair

Licenses are Ed25519-signed tokens. Generate a keypair **once**:

```
make license-keypair        # or: python -m app.cli license-keypair
```

It prints two values. Handle them like this:

- `PAYTIENCE_LICENSE_PRIVATE_KEY` — **server only.** Put it in the server's environment. Never ship it in a
  client build, never commit it, never paste it anywhere a customer could reach. The CLI prints it once and does
  not write it to disk.
- `PAYTIENCE_LICENSE_PUBLIC_KEY` — safe to ship. The `client` build uses it to verify tokens.

## Issuing, listing, revoking licenses

With `PAYTIENCE_LICENSE_PRIVATE_KEY` set in the environment:

```
python -m app.cli license-issue alice --tier lesser --days 365   # prints the token ONCE — give it to the customer
python -m app.cli license-issue me    --tier master              # no --days = never expires
make license-list                                                # key_id, subject, tier, expiry, revoked
python -m app.cli license-revoke <key_id>                        # immediately invalidates that license
```

A license is accepted only when its signature is authentic **and** its `key_id` is present, not revoked, and not
expired in the server's `licenses` table. Anything else fails closed. The tier returned is the one stored in the
table (so revoking or re-issuing is authoritative, regardless of what an old token claims).

## Developer password

Developer/admin features are gated by the developer password (the same lock used for the AnkhReflect option).
Only its argon2 **hash** is stored, as the `DEV_PASSWORD_HASH` constant in `app/api/dev.py`. To change the
password, generate a new hash and paste it into that constant, then rebuild:

```
make dev-hash               # prompts for the new password, prints its argon2 hash; the password itself is never stored
```

Routes can require it with the `require_dev` dependency (`app/api/deps.py`); the client sends it in the
`X-Dev-Password` header.

## HyperFrames (design + motion language)

The web UI motion layer (`frontend/src/motion/*`, `hyperframes.css`) is adapted from **HyperFrames**
(github.com/heygen-com/hyperframes), licensed **Apache-2.0**. We read its units (count-up, chart-story,
grid-card-assemble, titlecard-lockup, aurora-drift, badge-pop, news-ticker, liquid-glass blocks) and re-implemented
the timings/eases in CSS keyframes + the Web Animations API; no HyperFrames or GSAP code or dependency is shipped.
Each ported file carries the header "Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0".

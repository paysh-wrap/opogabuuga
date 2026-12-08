# Signing app updates (audit #2) — owner steps

The app already knows how to check an Ed25519 signature. It is OFF until you put a public key in the code
(`UPDATE_SIGNING_PUBLIC_KEY` in `backend/app/updater.py` is empty today, so updates install exactly as before).

1. Generate the key pair on your own PC (never commit the private key):
   ```
   python -c "import base64;from cryptography.hazmat.primitives import serialization as s;from cryptography.hazmat.primitives.asymmetric import ed25519 as e;k=e.Ed25519PrivateKey.generate();open('update_signing.key','wb').write(k.private_bytes(s.Encoding.Raw,s.PrivateFormat.Raw,s.NoEncryption()));print(base64.b64encode(k.public_key().public_bytes(s.Encoding.Raw,s.PublicFormat.Raw)).decode())"
   ```
   It prints the PUBLIC key (base64, raw 32 bytes) and writes the private key (raw 32 bytes) to `update_signing.key`.
2. Public key (the printed value) -> the constant `UPDATE_SIGNING_PUBLIC_KEY` in `backend/app/updater.py`.
   That build then checks signatures.
3. Private key -> a GitHub Actions secret `UPDATE_SIGNING_KEY` (value: `base64 -w0 update_signing.key`). Keep an offline
   backup, then delete the local file.
4. CI step (text only, NOT applied; run after the zip is built, then upload `Paytience-Windows.zip.sig` as a release
   asset next to the zip):
   ```
   - run: echo "$KEY" | base64 -d > k.bin
   - run: python -c "from cryptography.hazmat.primitives.asymmetric import ed25519 as e;k=e.Ed25519PrivateKey.from_private_bytes(open('k.bin','rb').read());open('Paytience-Windows.zip.sig','wb').write(k.sign(open('Paytience-Windows.zip','rb').read()))"
   - run: rm k.bin
     env: { KEY: "${{ secrets.UPDATE_SIGNING_KEY }}" }   # (set `env` on the first step)
   ```
Order: ship the CI signing first, then a build that carries the public key. A build with a key refuses any update that
has no valid `.sig` (signature over the zip bytes, raw 64 bytes or base64), installs nothing, and shows the error banner.

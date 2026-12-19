# Home-server pilot

This deployment is for synthetic data only. It has its own Docker Compose project, PostgreSQL volume, and Django credentials. It does not use the developer's database or any existing service's volumes. Do not load real records or run official calculations.

## Private access

The Tailscale app publishes only to `127.0.0.1:18080` on the server; PostgreSQL has no host port. Use HTTPS Tailscale Serve, not Funnel or HTTP Serve. The app relies on Serve to replace the Tailscale login and HTTPS forwarding headers. Never expose the backend directly or put an untrusted proxy in front. Use a current Docker Engine that enforces loopback-only publishing.

Configure the pilot Tailscale login names in `SCHOOL_PILOT_LOGINS` (comma-separated). Missing or unlisted identities get a 403 before any page or static file is served. An allowed identity still needs its own Django login and is subject to school roles and permissions. The app allowlist doesn't change network access to other services.

Enable HTTPS certificates in the tailnet that owns the server. For a tester on a different tailnet, share only the pilot machine and have them accept using their allowlisted login. In the server owner's tailnet access policy, grant the tester TCP `8443` to the server's Tailscale IP. Review existing wildcard rules before sharing: a narrow grant does not override a broader one. Don't grant access to SSH or other services for pilot testing. Open the private URL shown by `tailscale serve status` while connected to Tailscale.

## Optional LAN access

Use the separate [LAN Compose overlay](../compose.pilot-lan.yaml) on a trusted home network only. It runs a second Django instance against the **same** PostgreSQL database and release code. Caddy listens on the server's LAN IP at TCP 8444 and only forwards requests from the configured home subnet. Django still requires staff sign-in and applies the same roles. The two URLs have separate browser sessions; sign in on each as needed.

Create a private `~/school-pilot/pilot-lan.env` with `SCHOOL_PILOT_LAN_IP` (server LAN IPv4) and `SCHOOL_PILOT_LAN_SUBNET` (trusted IPv4 subnet in CIDR notation). Keep the server's LAN IP reserved, and do not forward the port on the router. From the release directory:

```sh
lan() { docker compose --env-file "$HOME/school-pilot/pilot.env" \
  --env-file "$HOME/school-pilot/pilot-lan.env" \
  -f compose.pilot.yaml -f compose.pilot-lan.yaml "$@"; }
lan up -d --build lan-app lan-proxy
```

Export **only the public root certificate** from Caddy's persistent storage, and install it as trusted on the two pilot devices. Transfer it over a trusted channel such as SSH; never copy its private key or bypass browser certificate warnings.

```sh
umask 077
lan cp lan-proxy:/data/caddy/pki/authorities/local/root.crt "$HOME/school-pilot/lan-root.crt"
openssl x509 -in "$HOME/school-pilot/lan-root.crt" -noout -fingerprint -sha256
```

Open `https://<server LAN IPv4>:8444` with Tailscale off. On later releases, build and update both app instances from the same revision. Back up the database before migrations; stop writes on both instances if a consistent rollback point is required.

## Staff accounts

Sign in as a school principal (the synthetic seed supplies `demo-admin`). Open **Users → Add staff user**, choose a login ID and temporary password, and enable **Require a password change at first sign-in**. After saving, use **Manage staff access** to assign only the intended classes or subjects. Testers still need their own Tailscale network access and an entry in the application's allowlist; creating a Django account changes neither.

## Deploy a tested release

Keep each reviewed source release under `~/school-pilot/releases/`, with the private environment file and backups outside the source. Keep that parent directory private. Configure `~/school-pilot/pilot.env` (mode `0600`) with unique, generated values for `DJANGO_SECRET_KEY` and `DB_PASSWORD`; `DB_NAME` and `DB_USER` for the dedicated PostgreSQL instance; the exact Serve hostname in `SCHOOL_PILOT_HOST`; and `SCHOOL_PILOT_LOGINS`. Set `PILOT_ENV_FILE` to that file's absolute path and `PILOT_IMAGE_TAG` to the release tag. Do not print the expanded Compose config; it contains secrets.

From the intended release directory:

```sh
dc() { docker compose --env-file "$HOME/school-pilot/pilot.env" -f compose.pilot.yaml "$@"; }
dc config --quiet
dc build app
dc up -d --wait db
dc run --rm app python manage.py check --deploy --fail-level WARNING
# Before migrating an existing pilot, take and verify a backup (below).
dc run --rm app python manage.py migrate --noinput
# First deployment only: seed once and set unique passwords privately.
dc run --rm app python manage.py seed_demo --with-admin
dc up -d app
```

Enable the HTTPS listener only after configuring the identity allowlist:

```sh
sudo tailscale serve --bg --https=8443 http://127.0.0.1:18080
tailscale serve status
```

Check HTTPS sign-in, a disallowed identity, static assets, teacher and principal scopes, and an individual draft save using synthetic marks. Keep initial passwords out of chat and logs. Use separate accounts for the two testers.

Jarvis's first deployment stored its generated bootstrap passwords in a mode-`0600` `initial-logins.txt` outside the release directory. Read it only from a private SSH session. Both users must choose a new password at first sign-in. Remove the bootstrap file once both credentials have been replaced.

## Backup and rollback

Quiesce app writes before the pre-migration backup if a consistent rollback point is required. Keep the previous app image and review migration reversibility before changing releases. Create the dump with restrictive permissions:

```sh
umask 077
backup="$HOME/school-pilot/backups/pre-update-$(date -u +%Y%m%dT%H%M%SZ).dump"
dc exec -T db sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$backup"
dc exec -T db pg_restore --list < "$backup"
```

Test the dump by restoring it into a disposable database and checking the synthetic dataset. Listing the archive is not a restore test. On failure, don't point the previous app at an incompatible schema: restore to a fresh database or reverse migrations only when reviewed and verified. A dump on the same disk is useful for migration rollback but not for disk-loss recovery.

The initial Jarvis restore drill recovered all 40 synthetic students and both seeded assessments in a disposable database. This checked the pilot dump and restore path, not off-host recovery or production readiness.

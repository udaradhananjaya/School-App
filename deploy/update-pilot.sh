#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export GIT_TERMINAL_PROMPT=0

root="${SCHOOL_PILOT_ROOT:-$HOME/school-pilot}"
cd "$root"
exec 9>update.lock
flock -n 9 || exit 0

if [[ -e migration-recovery-required ]]; then
    echo "Pilot updates paused: see $root/migration-recovery-required" >&2
    exit 1
fi

previous=$(basename "$(readlink current)")
[[ -d "releases/$previous" ]]
git --git-dir=source.git fetch --quiet --no-tags origin refs/heads/pilot:refs/heads/pilot
revision=$(git --git-dir=source.git rev-parse --verify 'refs/heads/pilot^{commit}')
release="$root/releases/$revision"
[[ "$revision" != "$previous" ]] || exit 0
if [[ -f failed-revision && "$(cat failed-revision)" == "$revision" ]]; then
    exit 0
fi

compose() {
    local tag=$1 path="$root/releases/$1"
    shift
    PILOT_IMAGE_TAG="$tag" docker compose --env-file "$root/pilot.env" \
        --env-file "$root/pilot-lan.env" -f "$path/compose.pilot.yaml" \
        -f "$path/compose.pilot-lan.yaml" "$@"
}

switched=0
schema_started=0
scratch=$(mktemp -d "$root/.update.XXXXXXXX")
finish() {
    local result=$?
    if (( result != 0 )); then
        printf '%s\n' "$revision" > failed-revision
        if (( schema_started )); then
            compose "$revision" stop app lan-app || true
            echo "Pilot stopped; check the migration recovery marker before restarting." >&2
        elif (( switched )); then
            echo "Switch failed; restoring the previous app images." >&2
            if ! compose "$previous" up -d --no-deps --no-build app lan-app lan-proxy; then
                echo "Previous release did not restart; operator intervention needed." >&2
            fi
        fi
    fi
    rm -rf -- "$scratch"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "Preparing pilot revision $revision"
if [[ ! -d "$release" ]]; then
    mkdir "$scratch/source"
    git --git-dir=source.git archive "$revision" | tar -xf - -C "$scratch/source"
    mv "$scratch/source" "$release"
fi
compose "$revision" config --quiet
compose "$revision" build app lan-app
for service in app lan-app; do
    compose "$revision" run --rm -T --no-deps "$service" \
        python manage.py check --deploy --fail-level WARNING
done
compose "$revision" run --rm -T --no-deps --user 0:0 \
    -e DJANGO_SETTINGS_MODULE=config.settings \
    -v "$release/backend/tests:/app/backend/tests:ro" app python manage.py test tests

plan=$(compose "$revision" run --rm -T --no-deps app python manage.py migrate --plan)
switched=1
compose "$previous" stop app lan-app
if [[ "$plan" != $'Planned operations:\n  No planned migration operations.' ]]; then
    backup="$root/backups/pre-$revision-$(date -u +%Y%m%dT%H%M%SZ).dump"
    compose "$previous" exec -T db sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' \
        > "$scratch/database.dump"
    compose "$previous" exec -T db pg_restore --list < "$scratch/database.dump" > /dev/null
    mv "$scratch/database.dump" "$backup"
    printf 'Previous release: %s\nCandidate: %s\nBackup: %s\n' \
        "$previous" "$revision" "$backup" > migration-recovery-required
    schema_started=1
    compose "$revision" run --rm -T --no-deps app python manage.py migrate --noinput
fi

compose "$revision" up -d --no-deps --no-build app lan-app lan-proxy
compose "$revision" exec -T lan-proxy cat /data/caddy/pki/authorities/local/root.crt \
    > "$scratch/lan-root.crt"
lan_ip=$(sed -n 's/^SCHOOL_PILOT_LAN_IP=//p' pilot-lan.env)
tailnet_host=$(sed -n 's/^SCHOOL_PILOT_HOST=//p' pilot.env)
for url in "https://$lan_ip:8444" "https://$tailnet_host:8443"; do
    tls=()
    if [[ "$url" == "https://$lan_ip:8444" ]]; then
        tls=(--cacert "$scratch/lan-root.crt")
    fi
    curl --noproxy '*' --retry 6 --retry-all-errors --retry-delay 2 --max-time 8 \
        -fsS "${tls[@]}" "$url/login/" -o "$scratch/login.html"
    grep -q 'name="csrfmiddlewaretoken"' "$scratch/login.html"
    curl --noproxy '*' -fsS --max-time 8 "${tls[@]}" "$url/static/school.css" -o /dev/null
done
ln -s "releases/$revision" "$scratch/current"
mv -Tf "$scratch/current" current
rm -f -- failed-revision migration-recovery-required
echo "Pilot updated to $revision (previously $previous)"

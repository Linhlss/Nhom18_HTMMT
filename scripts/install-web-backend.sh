#!/usr/bin/env bash
# Install a protected code release and two services inside the existing Ubuntu VM.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Run with sudo inside Ubuntu VM' >&2; exit 2; }
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || { echo 'Ubuntu 24.04 required' >&2; exit 2; }
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
# The worker rejects writable release ancestry. Give the operator the reason before installation.
for parent in / /opt; do
  read -r owner mode < <(stat -Lc '%u %a' "$parent")
  if [[ $owner != 0 ]] || (( 8#$mode & 8#022 )); then
    printf 'Release ancestor must be root-owned and protected from group/other writes: %s\n' "$parent" >&2
    exit 2
  fi
done
# Deploying while the backend has a job would interrupt it. Recovery must be deliberate.
if systemctl is-active --quiet nhom18-api; then
  echo 'Stop API and worker deliberately after checking active jobs before installing a new release.' >&2
  exit 2
fi
if systemctl is-active --quiet nhom18-worker; then
  echo 'Stop worker deliberately before replacing its code release.' >&2
  exit 2
fi
/usr/bin/python3 -c 'import mininet, sqlite3'
command -v ovs-vsctl >/dev/null
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv
id nhom18-api >/dev/null 2>&1 || useradd --system --home-dir /var/lib/nhom18-api --shell /usr/sbin/nologin nhom18-api
install -d -o root -g root -m 0755 /opt/nhom18 /opt/nhom18/releases
install -d -o root -g nhom18-api -m 0750 /var/lib/nhom18-worker /var/lib/nhom18-worker/runs
install -d -o root -g nhom18-api -m 0750 /var/lib/nhom18-tv3
install -d -o root -g root -m 0700 /var/lib/nhom18-worker/state
install -d -o nhom18-api -g nhom18-api -m 0700 /var/lib/nhom18-api
install -d -o root -g nhom18-api -m 0750 /etc/nhom18
if [[ ! -f /etc/nhom18/api.token ]]; then
  /usr/bin/python3 -c 'import secrets; print(secrets.token_urlsafe(48))' > /etc/nhom18/api.token
  chown nhom18-api:nhom18-api /etc/nhom18/api.token
  chmod 0600 /etc/nhom18/api.token
fi
source_sha=$(git -C "$project_dir" rev-parse HEAD)
[[ -z $(git -C "$project_dir" status --porcelain --untracked-files=no) ]] || { echo 'Commit tracked code changes before installation' >&2; exit 2; }
release_dir=$(mktemp -d "/opt/nhom18/releases/$(date -u +%Y%m%dT%H%M%SZ)-${source_sha:0:12}-XXXX")
git -C "$project_dir" archive HEAD backend workload control topology tools measurement analysis scripts tests docs deploy | tar -x -C "$release_dir"
printf '%s\n' "$source_sha" > "$release_dir/RELEASE_SHA"
chown -R root:root "$release_dir"
chmod -R go-w "$release_dir"
chmod 0755 "$release_dir"
[[ -x /opt/nhom18/venv/bin/python ]] || /usr/bin/python3 -m venv /opt/nhom18/venv
/opt/nhom18/venv/bin/pip install --requirement "$release_dir/backend/requirements.lock"
ln -sfn "$release_dir" /opt/nhom18/current
install -o root -g root -m 0644 "$release_dir/deploy/systemd/nhom18-worker.service" /etc/systemd/system/
install -o root -g root -m 0644 "$release_dir/deploy/systemd/nhom18-api.service" /etc/systemd/system/
if [[ -d /etc/needrestart/conf.d ]]; then
  # Automatic updates otherwise restart Open vSwitch every day and wipe the running testbed.
  install -o root -g root -m 0644 "$release_dir/deploy/needrestart/nhom18.conf" /etc/needrestart/conf.d/
fi
systemctl daemon-reload
systemctl enable nhom18-worker nhom18-api
systemctl start nhom18-worker nhom18-api
# Readiness checks do not print the bearer token.
/opt/nhom18/venv/bin/python - <<'PY'
import json, pathlib, time, urllib.request
secret = pathlib.Path('/etc/nhom18/api.token').read_text().strip()
for attempt in range(50):
    try:
        request = urllib.request.Request('http://127.0.0.1:8080/api/v1/health/ready', headers={'Authorization': 'Bearer ' + secret})
        with urllib.request.urlopen(request, timeout=2) as response:
            print(json.dumps({'backend_ready': json.load(response)}))
        break
    except Exception:
        if attempt == 49:
            raise
        time.sleep(.2)
PY

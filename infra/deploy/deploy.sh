#!/usr/bin/env bash
# Runs on the server as `saathi` after CI has copied the code to /opt/au-saathi/app.
# Installs the locked dependencies, restarts the bank then the agent, and waits for both
# to answer. A restart drops a call in progress, so deploy between calls.
set -euo pipefail

APP=/opt/au-saathi/app
export PATH="$HOME/.local/bin:$PATH"
cd "$APP"

if [[ ! -f .env ]]; then
    echo ".env is missing in $APP; copy it once by hand (infra/deploy/README.md)" >&2
    exit 1
fi
chmod 600 .env

echo "== dependencies (uv.lock, Python 3.12)"
uv sync --frozen --no-dev --python 3.12 --compile-bytecode --quiet

wait_for() {  # name url
    for _ in $(seq 1 40); do
        if curl -fs -o /dev/null "$2"; then echo "   $1 is up"; return 0; fi
        sleep 1
    done
    echo "   $1 did not come up; last log lines:" >&2
    journalctl -u "au-$1" -n 40 --no-pager >&2 || true
    return 1
}

echo "== restart"
sudo /usr/bin/systemctl restart au-bank.service
wait_for bank http://127.0.0.1:8001/ready
sudo /usr/bin/systemctl restart au-agent.service
wait_for agent http://127.0.0.1:8000/health

echo "== deployed $(cat REVISION 2>/dev/null || echo 'unknown revision')"

# Deploying to EC2 (no Docker)

One AWS EC2 instance in Mumbai runs both services. GitHub Actions deploys it. Decision 80 has the reasons.

| Item | Value |
| --- | --- |
| Instance | `au-sathi-agent`, t4g.small (2 vCPU, 2 GB, arm64), Ubuntu 26.04, ap-south-1b |
| Address | 3.111.55.144 (not an Elastic IP yet: it changes if the instance is stopped) |
| App folder | `/opt/au-saathi/app` (repo root; `.env` lives here) |
| User | `saathi` owns the folder and runs both services |
| Bank | systemd `au-bank`, `127.0.0.1:8001` |
| Agent | systemd `au-agent`, `127.0.0.1:8000` |
| Front door | Nginx on port 80 (and 443 once TLS is set up) |

## What is public

| Path | Goes to | Notes |
| --- | --- | --- |
| `/plivo/*` | agent | `/plivo/ws` is the call audio WebSocket |
| `/app/` | bank | The ops console. `/` redirects here |
| `/console/*`, `/demo/*` | bank | Need `CONSOLE_PASSWORD` |
| `/health`, `/ready` | bank | `/ready` checks the database |
| `/session/*`, `/tools/*`, `/docs` | nothing (404) | Agent-to-bank API stays on localhost |

## How a deploy runs

`.github/workflows/deploy.yml` runs on every push to `main`, and by hand from the Actions tab.

1. **check**: `uv sync --frozen`, `ruff check .`, `pytest -m "not db"`. No database or `.env` is needed.
2. **console**: `npm ci` and `npm run build` in `services/console`.
3. **deploy**: rsync the checkout and the built console to `/opt/au-saathi/app`, then run `infra/deploy/deploy.sh` on the server. That script runs `uv sync --frozen --no-dev`, restarts the bank and waits for `/ready`, then restarts the agent and waits for `/health`.

rsync never touches `.env`, `.venv` or `.git` on the server. A deploy restarts the agent, which drops a call in progress, so deploy between calls.

## GitHub secrets (one time)

Add these under Settings → Secrets and variables → Actions → New repository secret.

| Secret | Value |
| --- | --- |
| `DEPLOY_HOST` | `3.111.55.144` (change it when an Elastic IP is attached) |
| `DEPLOY_SSH_KEY` | Whole contents of `.exclude/au-deploy-key` (the private key, including the BEGIN and END lines) |
| `DEPLOY_KNOWN_HOSTS` | Whole contents of `.exclude/deploy_known_hosts.txt` |

The deploy key is used for nothing else. It can log in only as `saathi`, and `saathi` may restart the two services and nothing more.

## First-time server setup (already done on 14 Dec 2026)

Run from the repo root on the laptop:

```bash
scp -i .exclude/user-key.pem -r infra/deploy ubuntu@<host>:/tmp/au-deploy
scp -i .exclude/user-key.pem .exclude/au-deploy-key.pub ubuntu@<host>:/tmp/au-deploy/deploy_key.pub
ssh -i .exclude/user-key.pem ubuntu@<host> \
  'sudo bash /tmp/au-deploy/bootstrap.sh <ip-with-dashes>.sslip.io /tmp/au-deploy/deploy_key.pub'
```

`bootstrap.sh` installs Nginx, certbot, uv and Python 3.12. It also adds 2 GB of swap, creates `saathi`, and installs the systemd units and the Nginx site. Running it again is safe. Run it again after changing a systemd unit.

### The server's `.env`

It is copied once by hand, never by CI. It is your laptop `.env` with these changes:

| Key | On the server |
| --- | --- |
| `DATABASE_ADMIN_URL`, `DATABASE_APP_PASSWORD`, `DATABASE_CONSOLE_PASSWORD` | Removed. Migrations and data loads stay on the laptop |
| `PUBLIC_BASE_URL` | `https://<ip-with-dashes>.sslip.io` |
| `CONSOLE_PASSWORD` | Set. The current value is in `.exclude/console-password.txt` on the laptop |
| `BANK_SERVICE_URL` | Not needed. The agent's unit sets `http://127.0.0.1:8001` |

To change a value, edit `/opt/au-saathi/app/.env` on the server as `saathi`, then restart both services.

## TLS (after an Elastic IP is attached)

Plivo needs `https` and `wss`. With a fixed address, sslip.io gives a hostname without buying a domain:

```bash
ssh -i .exclude/user-key.pem ubuntu@<host> \
  'sudo certbot --nginx -d <ip-with-dashes>.sslip.io --redirect --agree-tos -m <email> -n'
```

Then set `PUBLIC_BASE_URL` to that `https` address in the server `.env`, restart the agent, and point the Plivo number at it with `poe plivo-link --yes`. `poe plivo-link --restore --yes` points it back.

## Everyday commands

```bash
ssh -i .exclude/user-key.pem ubuntu@<host>
sudo systemctl status au-bank au-agent
sudo journalctl -u au-agent -f            # follow call logs
sudo systemctl restart au-bank au-agent
cat /opt/au-saathi/app/REVISION           # what is deployed
```

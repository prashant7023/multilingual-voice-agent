# Deploying to EC2 (no Docker)

One AWS EC2 instance in Mumbai runs both services. GitHub Actions deploys it. Decisions 80 and 82 have the reasons.

| Item | Value |
| --- | --- |
| Instance | `au-sathi-agent`, t4g.small (2 vCPU, 2 GB, arm64), Ubuntu 26.04, ap-south-1b |
| Address | `au-sathi.prashantsh.in` → Elastic IP 16.4.87.25 (A record at GoDaddy) |
| App folder | `/opt/au-saathi/app` (repo root; `.env` lives here) |
| User | `ubuntu` (the instance's normal user) owns the folder, runs both services and receives deploys |
| Bank | systemd `au-bank`, `127.0.0.1:8001` |
| Agent | systemd `au-agent`, `127.0.0.1:8000` |
| Front door | Nginx on 80 and 443 (Let's Encrypt certificate from certbot) |

## What is public

| Path | Goes to | Notes |
| --- | --- | --- |
| `/` | redirect | To the public home page, `/app/` |
| `/plivo/*` | agent | `/plivo/ws` is the call audio WebSocket |
| `/web/ws` | agent | The demo page's call audio. Needs a ticket from `/try/call` |
| `/try/*` | bank | The demo page: tickets, and its own call's record, feed and SMS. No password; limits in `aus_bank/web_calls.py` |
| `/app/` | bank | Home page (`/app/`), call page (`/app/#/try`) and the ops console (`/app/#/live` and on) |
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
| `DEPLOY_HOST` | `16.4.87.25` (the Elastic IP). The public name is set in the Nginx site and in the workflow's `PUBLIC_HOST` |
| `DEPLOY_SSH_KEY` | Whole contents of `.exclude/user-key.pem`, the key the instance accepts for `ubuntu` |
| `DEPLOY_KNOWN_HOSTS` | Whole contents of `.exclude/deploy_known_hosts.txt` |

GitHub logs in as `ubuntu`, which has `sudo`, so this secret gives full control of the server. Keep the repository's Actions locked down: no workflows from forks, and only trusted actions. If the key may have leaked, make a new key pair in AWS, put its public key in `/home/ubuntu/.ssh/authorized_keys`, remove the old one, and update the secret.

## First-time server setup (already done on 14 Dec 2026)

Run from the repo root on the laptop:

```bash
scp -i .exclude/user-key.pem -r infra/deploy ubuntu@<host>:/tmp/au-deploy
ssh -i .exclude/user-key.pem ubuntu@<host> 'sudo bash /tmp/au-deploy/bootstrap.sh'
```

`bootstrap.sh` installs Nginx, certbot, uv and Python 3.12. It also adds 2 GB of swap, creates the app folder for `ubuntu`, and installs the systemd units and the Nginx site. Running it again is safe. Run it again after changing a systemd unit. Once certbot has added TLS to the Nginx site, `bootstrap.sh` leaves the site alone: change it by hand on the server, then copy the result back to `infra/deploy/nginx/`.

### The server's `.env`

It is copied once by hand, never by CI. It is your laptop `.env` with these changes:

| Key | On the server |
| --- | --- |
| `DATABASE_ADMIN_URL`, `DATABASE_APP_PASSWORD`, `DATABASE_CONSOLE_PASSWORD` | Removed. Migrations and data loads stay on the laptop |
| `PUBLIC_BASE_URL` | `https://au-sathi.prashantsh.in` |
| `CONSOLE_PASSWORD` | Set. The current value is in `.exclude/console-password.txt` on the laptop |
| `BANK_SERVICE_URL` | Not needed. The agent's unit sets `http://127.0.0.1:8001` |

To change a value, edit `/opt/au-saathi/app/.env` on the server, then restart both services.

## TLS

Plivo needs `https` and `wss`, and browsers only allow the microphone on an `https` page. Once the A record resolves:

```bash
ssh -i .exclude/user-key.pem ubuntu@au-sathi.prashantsh.in \
  'sudo certbot --nginx -d au-sathi.prashantsh.in --redirect --agree-tos --register-unsafely-without-email -n'
```

certbot renews the certificate by itself (a systemd timer). Then set `PUBLIC_BASE_URL` to that `https` address in the server `.env`, restart the agent, and point the Plivo number at it with `poe plivo-link --yes`. `poe plivo-link --restore --yes` points it back.

## Everyday commands

```bash
ssh -i .exclude/user-key.pem ubuntu@au-sathi.prashantsh.in
sudo systemctl status au-bank au-agent
sudo journalctl -u au-agent -f            # follow call logs
sudo systemctl restart au-bank au-agent
cat /opt/au-saathi/app/REVISION           # what is deployed
```

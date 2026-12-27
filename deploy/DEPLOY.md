# ArchiCraft AI — always-on hosting (laptop can be off)

Today the site runs on your laptop through a Cloudflare quick tunnel: laptop off = site off, and the link changes.
This guide moves it to a cloud server that runs 24/7, with a fixed address and HTTPS.

What runs where
- Database: Neon (already in the cloud, nothing changes).
- Website + API: ONE small Linux server with Docker. Caddy serves the website and gets the HTTPS certificate;
  the Python API runs next to it. Files in `deploy/`: `Dockerfile.api`, `docker-compose.yml`, `Caddyfile`,
  `requirements-server.txt`, and `.dockerignore` in the project root.
- Address: a free DuckDNS name, e.g. `archicraft.duckdns.org` (you pick the name).

Why not the free hosts: ArchiCraft needs about 2+ CPU cores and 4+ GB RAM to draw a design in under a minute.
Render's free plan is 512 MB / 0.1 CPU and sleeps after 15 minutes; Hugging Face free CPU Spaces now need a paid
plan; DigitalOcean's student credit has ended. So use one of these two:

| Option | Cost | Power | Catch |
|---|---|---|---|
| **A. Oracle Cloud Always Free (recommended)** | free, no end date | 2 ARM cores, 12 GB RAM (Oracle halved the free limit on 15 Jun 2026) | needs a real debit/credit card for identity check (not charged); new VMs sometimes say "out of capacity" - try another time or region |
| **B. Azure for Students** (GitHub Student Pack / CUST email) | $100 credit, no card | B2als_v2 in Central India: 2 cores, 4 GB (cheapest 4 GB size; about 4-5 months of 24/7 on the credit, B2s as fallback) | credit runs out; stop the VM when not needed |
| **C. Hostinger VPS** (paid, monthly) | KVM 2 or bigger | 2+ vCPU, 8 GB RAM | choose Ubuntu 24.04; Hostinger *shared* / *web* hosting will NOT work (no Python server, no Docker) |

The steps are the same after the server exists.

---

## Step 1 — make the server

**Oracle (A):** cloud.oracle.com → sign up (choose home region Singapore or Mumbai, near Pakistan) →
Compute → Instances → Create → Image: **Canonical Ubuntu 24.04** → Shape: **Ampere VM.Standard.A1.Flex, 2 OCPU,
12 GB** (do NOT pick more: above the free limit Oracle disables the VM) → "Generate a key pair" and **download the private key** → Create. Then Networking → the VCN → Security
List → add Ingress rules for TCP **80** and **443** from `0.0.0.0/0`. Copy the instance's **public IP**.

**Hostinger (C):** hPanel → VPS → choose the plan → OS **Ubuntu 24.04** (plain, no panel) → set a root
password or add an SSH key → Create. In the VPS page open **Firewall** and allow TCP **22, 80, 443**. Copy the **IP**.
Log in with `ssh root@<IP>` (Step 3) and run Step 4 without `sudo usermod` (root already has Docker rights).

**Azure (B):** portal.azure.com (sign in with the student account) → Virtual machines → Create → Ubuntu 24.04,
size **Standard_B2als_v2** (or **B2s** if not offered), region **Central India**, authentication "SSH public key" (download the key) → Networking: allow **HTTP 80, HTTPS 443, SSH 22**
→ Create. Copy the **public IP**.

## Step 2 — free address (DuckDNS)
duckdns.org → sign in with Google → type a name (e.g. `archicraft`) → add → put the server's public IP in
"current ip" → update ip. Your address is now `archicraft.duckdns.org`.

### Own domain instead of DuckDNS (optional)
If you buy a domain (Hostinger, Namecheap, PKNIC for `.pk`): in its DNS page add an **A record**: name `@`, value =
the server IP (and another A record `www` → same IP). Wait 5-30 minutes, then use that domain as `SITE_DOMAIN` in Step 5.

## Step 3 — log in to the server (Windows PowerShell)
```powershell
ssh -i C:\path\to\the-key.key ubuntu@<PUBLIC-IP>        # Azure user is the one you chose, e.g. azureuser
```
(If Windows complains about key permissions: right-click the key → Properties → Security → leave only your user.)

## Step 4 — install Docker and get the code (on the server)
```bash
sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
sudo usermod -aG docker $USER && newgrp docker
git clone https://github.com/saadali13/AI-Driven-Building-Architectural-Design-System.git archicraft
cd archicraft
```
The repo is private? GitHub → Settings → Developer settings → Fine-grained token (read-only, this repo) and use it
as the password when git asks. Never paste the token in a chat.

## Step 5 — secrets (type them on the server; never commit, never paste in chat)
```bash
nano .env
```
Put the same lines you have in your laptop's `.env` (DATABASE_URL for Neon, GEMINI_API_KEY, OAuth / SMTP keys if
you use them). Save: Ctrl+O, Enter, Ctrl+X. Then:
```bash
chmod 600 .env
echo "SITE_DOMAIN=archicraft.duckdns.org" > deploy/.env.site
```

## Step 5b — settings to put in the server `.env` (names only; values are yours)
Required: `DATABASE_URL` (Neon), `GEMINI_API_KEY`.
Optional, add only what you use:
- Sign-in buttons: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`,
  `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`. In each provider's console add this redirect address:
  `https://<your domain>/api/auth/oauth/callback/google` (`/github`, `/facebook` for the others).
- E-mail (sign-up links, password reset): `ARCHAI_SMTP_HOST`, `ARCHAI_SMTP_PORT`, `ARCHAI_SMTP_USER`,
  `ARCHAI_SMTP_PASSWORD`, `ARCHAI_SMTP_FROM`.
- Bot check on sign-up (Cloudflare Turnstile, free): `ARCHAI_TURNSTILE_SITE_KEY`, `ARCHAI_TURNSTILE_SECRET`
  (add your domain in the Turnstile widget settings). Without them the site still works (honeypot only).
- Plans and payments are OFF by default (every account gets all exports; no pricing or billing pages).
  To sell plans later: add `ARCHAI_BILLING_ENABLED=1` to `.env` AND build the website with
  `VITE_BILLING_ENABLED=1` (Step 6 build command: `sh -c "npm ci && VITE_BILLING_ENABLED=1 npm run build"`).
- Safepay sandbox (only when billing is on): `SAFEPAY_API_KEY`, `SAFEPAY_SECRET_KEY`, `SAFEPAY_WEBHOOK_SECRET`; webhook address in the
  Safepay sandbox dashboard: `https://<your domain>/api/payments/webhook/safepay`.
- Safepay LIVE (after Safepay approves your business): put the live keys in the three lines above and add
  `SAFEPAY_BASE_URL` (and `SAFEPAY_CHECKOUT_URL` only if Safepay's docs give a different checkout address) with the
  live API address from your Safepay production dashboard. Only https `getsafepay.com` addresses are accepted;
  without these two lines the site stays on the sandbox.
- Files in Neon: `ARCHAI_FILE_DB_CAP_MB=600` (default; stop copying files to Neon above this size),
  `ARCHAI_DRAWINGS_IN_DB=0` keeps only uploads in Neon (drawings stay on the server disk and can be re-made).
Do NOT put `ARCHAI_ALLOWED_ORIGIN` / `ARCHAI_PUBLIC_URL` in `.env`: the compose file sets them from `SITE_DOMAIN`.

## Step 6 — build the website and start everything
```bash
docker run --rm -v "$PWD/frontend-v2":/w -w /w node:22 sh -c "npm ci && npm run build"
docker compose --env-file deploy/.env.site -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml logs -f --tail=50      # Ctrl+C to stop watching
```
First build takes 5-10 minutes. Open **https://archicraft.duckdns.org** — the lock icon means HTTPS works.
Log in with your account (the data is in Neon, so all users and projects are already there).

## Step 7 — update after new commits
```bash
cd ~/archicraft
export OLD=$(git rev-parse HEAD)
git pull --ff-only && bash deploy/update.sh
```
`update.sh` builds the website first, starts the new version, waits until it answers, and goes back to the old one if it
does not. Check the folder name first (`ls ~`): on some servers it is `~/archicraft-app`.

## Emails (password reset, messages, quotations, receipts)
The site sends nothing until the server's own `.env` has the mail settings. Your laptop's `.env` is a different file.
1. Google account → Security → turn on 2-Step Verification.
2. https://myaccount.google.com/apppasswords → name it "ArchiCraft" → copy the 16 letters.
3. On the server: `cd ~/archicraft && bash deploy/setup_email.sh`. It asks for the Gmail address and the 16 letters (not
   shown), saves them, restarts the API and sends a test email.
4. Not arrived? Look in Spam, then `docker compose -f deploy/docker-compose.yml logs api | grep email`.
On your own computer do the same with `setup_email.bat`.
Gmail sends up to about 500 emails a day. For more, use a mail service (Brevo, Resend, Amazon SES) with your own domain and
put its host, user and password in the same five lines.
`.env.example` lists every setting.

## Builders' rates
`python -m generation.builder_quotes` (in the api container) opens each builder's page again and marks a rate that is no
longer printed there. Run it once a month; new builders and rates go into `data/costs/builder_rates.csv` with the page address.
The server restarts the site by itself after a reboot (`restart: unless-stopped`).

## Google search

The build writes a ready HTML file for every public page, with its own title, description and text, and `sitemap.xml`.
Page titles and descriptions are in `frontend-v2/src/seo/pages.ts`. The site address is there too (`SITE_URL`) and in
`frontend-v2/public/robots.txt`; change both if the domain changes.

Do this once, after the site is updated:

1. Open https://search.google.com/search-console, choose **Domain**, and type the domain.
2. Google shows a TXT record. Add it where you manage the domain's DNS, then press **Verify**.
3. Under **Sitemaps**, send `sitemap.xml`.
4. Under **URL inspection**, paste the home page address and press **Request indexing**. Do the same for the house-size pages.

A new title, picture or icon can take days or weeks to show in Google.

After new gallery houses, rules or builders' rates: `python scripts/build_search_pages.py`, then build the website.

## Checks before showing it to anyone
- Sign up, log in, log out on the phone and the laptop.
- Generate one 5 marla and one 1 kanal design; note the time.
- The admin console opens only for the admin account.
- `docker compose -f deploy/docker-compose.yml ps` shows `api` and `web` "running".

## Problems
- Site does not open: ports 80/443 not open in the cloud firewall (Step 1), or DuckDNS IP is wrong.
- "Too many certificates" / no lock icon: wait 1 hour; check `docker compose ... logs web`.
- Log in fails with 403: `ARCHAI_ALLOWED_ORIGIN` must be exactly `https://<your domain>` (the compose file sets it).
- Generation slow: on Azure (4 GB) set `ARCHAI_SOLVER_WORKERS=1` in `.env`; on Oracle (2 cores) also set `ARCHAI_SOLVER_WORKERS=1` if generation is slow.
- Gemini key refused: put a new key in `.env` on the server, then `docker compose ... up -d`.

## Tester accounts (homeowner, architect, contractor)
Accounts live in Neon, so making them once (on the laptop or on the server) works everywhere. On the server:
```bash
docker compose --env-file deploy/.env.site -f deploy/docker-compose.yml exec -it api python tools/create_tester.py --role homeowner
docker compose --env-file deploy/.env.site -f deploy/docker-compose.yml exec -it api python tools/create_tester.py --role architect
docker compose --env-file deploy/.env.site -f deploy/docker-compose.yml exec -it api python tools/create_tester.py --role contractor
```
You type the e-mail and the password (not shown). Run it again to reset a password. Do not start the e-mail with
"test" (those are hidden as test accounts). Tip: `yourgmail+architect@gmail.com` delivers to your own inbox.

## Where files are kept on the server
Designs and uploads are written to the Docker volumes `archi_output` and `archi_instance` (they survive restarts
and rebuilds) and copied to Neon as a backup. If the server is replaced, a design file that is missing on disk is
read back from Neon automatically. Never run `docker compose down -v` (the `-v` deletes the volumes).


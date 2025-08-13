# TriLink Wireless — Wi‑Fi Billing System

Production-ready Flask app for voucher-based Wi‑Fi access with time-limited sessions, MAC binding, usage monitoring, loyalty rewards, and admin reporting.

**Brand:** TriLink Wireless — *"Connect More. Pay Less."*  
**Contact:** katsdenzel@gmail.com · 0771 611570  
**Note:** The site and branding intentionally do **not** mention Mpererwe.

## Features
- User purchase & voucher redemption for Instant Surf (Daily), Flexi Surf (Weekly), and Endless Surf (Monthly)
- Admin pricing controls, voucher/token generation, view/ban devices by MAC
- Automatic disconnection when time expires (server-enforced + client countdown)
- Session heartbeat & usage logging
- Daily & monthly revenue/transaction reports (CSV export)
- Loyalty points (1 point per UGX 1,000). Automatic rewards at 3, 6, 12 months.
- Simple responsive UI with your uploaded logo

## Quickstart (Local)
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # then edit secrets
python app.py
```
Visit http://127.0.0.1:5000

Admin login is seeded on first run from `.env` (email & password). Change immediately after deploying.

## Deploy
- **Render/Heroku/Dokku:** use `Procfile` and `Dockerfile` provided, or `gunicorn app:app`.
- **Docker**
```bash
docker build -t trilink-wifi .
docker run -p 5000:5000 --env-file .env trilink-wifi
```
> GitHub Pages is static; use Render/Heroku/Fly.io/VPS for the backend. Push this folder to GitHub, then deploy with one click on Render (Flask).

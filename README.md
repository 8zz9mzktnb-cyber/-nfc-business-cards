# NFC Business Cards — MVP

Flask application for creating mobile business-card pages from a business website URL. Includes a password-protected admin area, editable business details, and public pages at `/p/<slug>`.

## Run locally

1. Install Python 3.12+.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env`; set a strong `SECRET_KEY` and `ADMIN_PASSWORD`.
5. Run `python app.py` and open `http://127.0.0.1:8000/admin`.

Deploy using the included Dockerfile on a host with persistent storage for `instance/nfc.sqlite3`. Set environment variables and back up the database.

## Limitations and production checklist

Metadata extraction is best-effort; sites requiring JavaScript, login, or blocking bots may not parse. Public pages currently reference external image URLs. This is an early MVP, not production-audited: add CSRF protection, rate limiting, robust DNS-rebinding/redirect egress protection, image proxying and validation, secure cookie settings, monitoring, and backups before public launch. Test the service from Belarusian mobile and fixed networks before promising VPN-free access.
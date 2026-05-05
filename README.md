# Otodom Daily Listing Monitor

Automatically monitors Otodom.pl for new housing listings matching your criteria and sends email alerts when new listings are found.

## Features

- ✅ Daily scraping of Otodom.pl search results
- ✅ Tracks listing history (never sends duplicate alerts)
- ✅ HTML email notifications with clickable links
- ✅ Zero external services (just `requests` + `smtplib`)
- ✅ Lightweight, simple to deploy

## Prerequisites

- Python 3.7+
- Gmail account with [App Password](https://myaccount.google.com/apppasswords) enabled (or equivalent SMTP credentials)

## Setup

### 1. Create virtual environment and install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure credentials

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env`:
```
OTODOM_URL=https://www.otodom.pl/pl/wyniki/sprzedaz/... (already set)

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-16-char-app-password
EMAIL_FROM=your-email@gmail.com
EMAIL_TO=jaroslaw.ksiazek@xebia.com
```

**Gmail setup:**
1. Go to https://myaccount.google.com/apppasswords
2. Select "Mail" and "Windows Computer" (or your device)
3. Copy the 16-character password and paste into `.env` as `SMTP_PASSWORD`

### 3. Test the scraper

```bash
source venv/bin/activate
python3 scraper.py
```

**First run:** All 37 current listings are saved as "seen" — no email sent  
**Second run:** If no new listings, no email — run log updates  
**New listings appear:** Email is sent immediately

## Usage

### Manual run
```bash
source venv/bin/activate
python3 scraper.py
```

### Automatic daily run (Claude Routines)

Use the `/schedule` skill in Claude Code:

```
/schedule "0 8 * * *" "cd /Users/jksiazek/otodom-daily-research && source venv/bin/activate && python3 scraper.py"
```

This runs every day at 8 AM local time.

## How it works

1. **Fetch:** Requests the Otodom.pl search URL and extracts listing data from the `__NEXT_DATA__` JSON embedded in the HTML
2. **Compare:** Loads `data/history.json` and checks which listing IDs are new
3. **Alert:** If new listings found, builds an HTML email and sends via SMTP
4. **Save:** Updates history and run log

## Output

Each run produces console output:
```
[2026-05-05T10:16:14.362549] Starting Otodom scrape...
✓ Fetched 37 listings
Found 3 new listings
✓ History updated (40 total seen)
Sending email with 3 new listing(s)...
✓ Email sent to jaroslaw.ksiazek@xebia.com
[2026-05-05T10:16:15.383510] Done.
```

Run history is also stored in `data/history.json` for reference.

## Files

- `scraper.py` — Main scraper script
- `requirements.txt` — Python dependencies
- `.env` — Your credentials (gitignored, create from `.env.example`)
- `.env.example` — Credential template
- `data/history.json` — List of seen listing IDs and run log (auto-created)
- `venv/` — Python virtual environment (gitignored)

## Troubleshooting

**"Could not find __NEXT_DATA__ in response"**
- Otodom.pl may have changed their page structure
- Check if the URL is still valid and returns results
- Try running the test debug script

**"Username and Password not accepted"**
- Double-check Gmail App Password (16 chars, no spaces)
- Verify Gmail account is correct
- Make sure 2FA is enabled on your Google account before creating App Passwords

**Email sent but formatting is broken**
- Works best in Gmail, Outlook, Apple Mail
- Some email clients may strip CSS — content is still readable

## License

Personal use only.

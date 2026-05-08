#!/usr/bin/env python3

import os
import json
import re
import smtplib
import time
from datetime import datetime
from pathlib import Path
from email.message import EmailMessage

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv

load_dotenv()

OTODOM_URL = os.getenv("OTODOM_URL")
SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
EMAIL_FROM = os.getenv("EMAIL_FROM")
EMAIL_TO = os.getenv("EMAIL_TO")

DATA_DIR = Path(__file__).parent / "data"
HISTORY_FILE = DATA_DIR / "history.json"


def fetch_listings(url):
    """Fetch listings from Otodom and parse __NEXT_DATA__ JSON."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "pl-PL,pl;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Ch-Ua": "\"Not_A Brand\";v=\"8\", \"Chromium\";v=\"120\", \"Google Chrome\";v=\"120\"",
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": "\"Windows\"",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }

    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    try:
        print("Fetching Otodom listings (with retry and backoff)...")
        resp = session.get(url, headers=headers, timeout=30)
        if resp.status_code == 403:
            raise Exception("Access denied (403). Otodom is blocking this request. Try again later or use a VPN.")
        resp.raise_for_status()
    except requests.RequestException as e:
        raise Exception(f"Failed to fetch Otodom URL: {e}")
    finally:
        session.close()

    match = re.search(
        r'<script id="__NEXT_DATA__"[^>]*>({.*?})</script>',
        resp.text,
        re.DOTALL
    )

    if not match:
        raise Exception("Could not find __NEXT_DATA__ in response")

    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as e:
        raise Exception(f"Failed to parse __NEXT_DATA__ JSON: {e}")

    listings = data.get("props", {}).get("pageProps", {}).get("data", {}).get("searchAds", {}).get("items", [])

    parsed = []
    seen_slugs = set()
    for listing in listings:
        try:
            slug = listing.get("slug", "")
            # Skip duplicates by slug
            if slug in seen_slugs:
                continue
            seen_slugs.add(slug)

            parsed.append({
                "id": str(listing.get("id")),
                "title": listing.get("title", ""),
                "price": listing.get("totalPrice", {}).get("value", 0),
                "area": listing.get("areaInSquareMeters", 0),
                "rooms": listing.get("roomsNumber", 0),
                "address": listing.get("location", {}).get("address", {}).get("label", ""),
                "slug": slug,
                "url": f"https://www.otodom.pl/pl/oferta/{slug}" if slug else ""
            })
        except (KeyError, TypeError):
            continue

    return parsed


def load_history():
    """Load history of seen listing IDs."""
    if not HISTORY_FILE.exists():
        return {"seen_ids": [], "runs": []}

    with open(HISTORY_FILE, "r") as f:
        return json.load(f)


def save_history(history):
    """Save history to disk."""
    DATA_DIR.mkdir(exist_ok=True)
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


def build_email_html(new_listings):
    """Build a clean HTML email body."""
    rows = ""
    for listing in new_listings:
        rows += f"""
        <tr>
            <td style="padding: 12px; border-bottom: 1px solid #ddd;">
                <a href="{listing['url']}" style="color: #0066cc; text-decoration: none; font-weight: bold;">
                    {listing['title']}
                </a>
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #ddd; text-align: right;">
                {listing['price']:,} PLN
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #ddd; text-align: center;">
                {listing['area']} m²
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #ddd; text-align: center;">
                {listing['rooms']} rooms
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #ddd;">
                {listing['address']}
            </td>
        </tr>
        """

    html = f"""
    <html>
    <head>
        <meta charset="UTF-8">
    </head>
    <body style="font-family: Arial, sans-serif; color: #333;">
        <h2>🏠 New Otodom Listings ({len(new_listings)} found)</h2>
        <p>New housing listings matching your criteria have been found on Otodom.pl</p>
        <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
            <thead>
                <tr style="background-color: #f5f5f5;">
                    <th style="padding: 12px; text-align: left; border-bottom: 2px solid #ddd;">Listing</th>
                    <th style="padding: 12px; text-align: right; border-bottom: 2px solid #ddd;">Price</th>
                    <th style="padding: 12px; text-align: center; border-bottom: 2px solid #ddd;">Area</th>
                    <th style="padding: 12px; text-align: center; border-bottom: 2px solid #ddd;">Rooms</th>
                    <th style="padding: 12px; text-align: left; border-bottom: 2px solid #ddd;">Location</th>
                </tr>
            </thead>
            <tbody>
                {rows}
            </tbody>
        </table>
        <p style="color: #666; font-size: 12px; margin-top: 30px;">
            This is an automated alert from your Otodom daily monitor.
        </p>
    </body>
    </html>
    """

    return html


def send_email(subject, html_body):
    """Send an email via Gmail SMTP."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = EMAIL_FROM
    msg["To"] = EMAIL_TO
    msg.set_content(html_body, subtype="html")

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(msg)
        print(f"✓ Email sent to {EMAIL_TO}")
    except Exception as e:
        raise Exception(f"Failed to send email: {e}")


def main():
    print(f"[{datetime.now().isoformat()}] Starting Otodom scrape...")

    try:
        listings = fetch_listings(OTODOM_URL)
        print(f"✓ Fetched {len(listings)} listings")
    except Exception as e:
        print(f"✗ Error fetching listings: {e}")
        return

    history = load_history()
    seen_ids = set(history.get("seen_ids", []))

    new_listings = [l for l in listings if l["id"] not in seen_ids]
    print(f"Found {len(new_listings)} new listings")

    all_ids = seen_ids | {l["id"] for l in listings}
    history["seen_ids"] = list(all_ids)

    run_log = {
        "timestamp": datetime.now().isoformat(),
        "total_fetched": len(listings),
        "new": len(new_listings)
    }
    history.setdefault("runs", []).append(run_log)
    save_history(history)
    print(f"✓ History updated ({len(all_ids)} total seen)")

    if new_listings:
        print(f"Sending email with {len(new_listings)} new listing(s)...")
        try:
            html = build_email_html(new_listings)
            send_email(f"🏠 Otodom Alert: {len(new_listings)} new listing(s)", html)
            print("✓ Alert email sent")
        except Exception as e:
            print(f"✗ Error sending email: {e}")
    else:
        print("No new listings found.")

    print(f"[{datetime.now().isoformat()}] Done.\n")


def list_listings():
    """List all current listings from Otodom (debug mode)."""
    try:
        listings = fetch_listings(OTODOM_URL)
        print(f"\n{'='*100}")
        print(f"Otodom Listings ({len(listings)} found)")
        print(f"{'='*100}\n")

        for i, listing in enumerate(listings, 1):
            print(f"{i:2d}. {listing['title']}")
            print(f"    💰 {listing['price']:>10,} PLN  |  📐 {listing['area']:.0f} m²  |  🏠 {listing['rooms']} rooms")
            print(f"    📍 {listing['address']}")
            print(f"    🔗 {listing['url']}")
            print()

        print(f"{'='*100}")
        print(f"Total: {len(listings)} listings")
    except Exception as e:
        print(f"Error listing: {e}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        list_listings()
    else:
        main()

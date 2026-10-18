# Hacktoberfest Hack Day — Thank-you Email Campaign

This folder contains an HTML email template with an animated banner, an interactive command-line sender, and the de-duplicated checked-in recipients from the two uploaded registration exports.

## Included files

- `send_emails.py` — interactive email sender with preview, test-send, confirmation-gated bulk-send, pacing, and a CSV log.
- `email_template.html` — responsive HTML email with clickable claim buttons, animated banner, and all 14 partner benefits/offers discussed.
- `assets/hacktoberfest_hero.gif` — animated pixel-sparkle banner (GIF animation may be reduced to its first frame in some email clients).
- `assets/hacktoberfest_hero_fallback.jpg` — static copy of the banner artwork.
- `participants.csv` — 103 unique, valid email addresses from records marked `checked-in` in the two supplied CSV exports. Duplicate addresses were merged.
- `.env.example` — SMTP configuration example.

## Requirements

- Python 3.9 or newer
- No third-party Python packages are required.
- An SMTP-enabled email account. For Gmail, use a Google **App Password** (requires 2-Step Verification); do not use your regular Google account password.

## Setup (Gmail example)

1. Unzip the folder and open Terminal in this folder.
2. Copy `.env.example` to `.env`.
3. Open `.env` and set `SMTP_USER`, `SMTP_PASSWORD`, and `FROM_EMAIL` to your sending account and its app password. Keep `.env` private and never upload it to GitHub or share it in chat.
4. In Terminal, run:

   ```bash
   python3 send_emails.py --count
   python3 send_emails.py --preview
   python3 send_emails.py
   ```

5. In the interactive menu, choose **1** to inspect the email in a browser, then choose **3** to send a test to your own email. Check Gmail, Promotions/Spam, links, image rendering, and mobile layout.
6. Only after the test looks correct, choose **4**. The program requires you to type the exact confirmation `SEND 103` before it sends the individual messages.

If `.env` is missing or incomplete, the script prompts for the account details; the password input is hidden. It does not store prompted credentials or include them in the send log.

## What gets sent

- One personalized email per unique checked-in address (no recipient list exposed to other attendees).
- A plain-text fallback and an HTML version.
- The animated banner is embedded inline in the email; it does not depend on an external image host.
- `send_log.csv` records timestamps, recipient addresses, sent/failed status, and error details. It never records SMTP credentials.

## Email-client limitations

Email clients block JavaScript inside messages, so in-email JavaScript interactions are not supported. Clickable claim buttons and links work as normal email links; visual motion comes from the animated GIF and has a static-first-frame fallback. CSS hover/animation effects may be stripped by Gmail, Outlook, or other clients.

## Recipient safety

The included CSV has a `status` column set to `checked-in`; the sender rejects rows with another status and de-duplicates email addresses. Review `participants.csv` before sending. This package is pre-populated with the 103 unique checked-in addresses found in the supplied exports. The sender does not contact anyone until test-send or bulk-send is explicitly selected.

## Offer terms

Benefits are presented as provider offers, not guaranteed entitlements. Eligibility, availability, claim windows, and provider terms can change; attendees should follow each provider's official claim page and conditions.

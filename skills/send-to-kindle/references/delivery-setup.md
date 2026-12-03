# Send-to-Kindle Delivery Setup Guide

## Choosing an Adapter

| Adapter | Max Raw EPUB Size | Headless? | Setup Time | Secrets Required? |
|---|---|---|---|---|
| `web` | 200 MB | No (drag & drop) | 0 sec | None |
| `smtp` | 14–48 MB (provider-dependent) | Yes | ~90 sec | SMTP App Password (env or OS Keychain) |
| `app` (macOS) | 200 MB | Semi (GUI) | ~1 min | None |
| `mailapp` (macOS) | Provider limit | Semi (clicks Send) | ~15 sec | None |
| `resend` | ~29 MB | Yes (HTTPS) | ~5 min | `RESEND_API_KEY` + verified domain |

## 90-Second Automated SMTP Setup

1. **Whitelist your sender on Amazon**
   - Open `https://www.amazon.com/mycd` -> **Preferences** -> **Personal Document Settings**.
   - Find your **Send-to-Kindle E-Mail** (e.g., `yourname.reader@kindle.com`).
   - Add your **exact** sender email address to **Approved Personal Document E-mail List** (Amazon requires the full email address, not just a domain).
   - **Avoid the "Verify Request" loop**: If your sender is `alice@gmail.com` and your Kindle is `alice@kindle.com`, Amazon frequently asks for manual email confirmation on every send. Rename your Kindle address prefix (e.g., `alice.k99@kindle.com`) to eliminate prompts.

2. **Create an App Password**
   - **Gmail** (`18 MB` safe raw cap): `https://myaccount.google.com/apppasswords` (requires 2FA).
   - **Fastmail** (`48 MB` safe raw cap): `https://app.fastmail.com/settings/security/apps`.
   - **iCloud** (`14 MB` safe raw cap): `https://account.apple.com/` -> Sign-In and Security -> App-Specific Passwords.

3. **Run interactive setup or configure env vars**
   ```bash
   python3 scripts/send_to_kindle.py setup
   python3 scripts/send_to_kindle.py test
   ```
   For headless/CI environments:
   ```bash
   export KINDLE_TO_EMAIL="alice.k99@kindle.com"
   export KINDLE_FROM_EMAIL="alice@gmail.com"
   export KINDLE_SMTP_PROVIDER="gmail"
   export KINDLE_SMTP_PASSWORD="<app-password>"
   ```

## Why USB & Unofficial APIs Are Excluded from Core

- **USB sideloading**: Kindles cannot read raw `.epub` files over USB (Amazon's cloud converts EPUB -> KFX), and 2024+ Kindles use MTP which requires third-party tools on macOS.
- **Unofficial reverse-engineered Amazon OAuth APIs**: Brittle against Amazon login/MFA/CAPTCHA changes and require storing high-privilege Amazon account tokens.

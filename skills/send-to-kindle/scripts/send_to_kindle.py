#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""
send_to_kindle.py — Optional, modular, zero-dependency EPUB delivery to Kindle.

Adapters (100% Python 3.9+ stdlib, ToS-compliant):
  - web      : Zero-config handoff (opens amazon.com/sendtokindle + reveals file; 200 MB cap)
  - smtp     : Automated email to @kindle.com via Gmail / Fastmail / iCloud / custom SMTP
  - app      : macOS "Send to Kindle.app" handoff (200 MB cap, zero stored secrets)
  - mailapp  : macOS Mail.app pre-filled draft with attachment (zero stored secrets)
  - resend   : Automated HTTPS delivery via Resend API (requires verified domain)

Security:
  Secrets are NEVER accepted via CLI flags and NEVER stored in config.json.
  Read strictly from environment variables (KINDLE_SMTP_PASSWORD / RESEND_API_KEY)
  or OS Keychain (macOS Keychain / Linux secret-tool).
"""

from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import platform
import shutil
import smtplib
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
import webbrowser
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "md2kindle"
CONFIG_FILE = CONFIG_DIR / "config.json"
KEYCHAIN_SERVICE = "md2kindle"

SEND_TO_KINDLE_WEB_URL = "https://www.amazon.com/sendtokindle"
AMAZON_MYCD_URL = "https://www.amazon.com/mycd"

SMTP_PRESETS: Dict[str, Dict[str, Any]] = {
    "gmail": {
        "host": "smtp.gmail.com",
        "port": 465,
        "tls": "ssl",
        "max_raw_mb": 18,
        "help_url": "https://myaccount.google.com/apppasswords",
    },
    "fastmail": {
        "host": "smtp.fastmail.com",
        "port": 465,
        "tls": "ssl",
        "max_raw_mb": 48,
        "help_url": "https://app.fastmail.com/settings/security/apps",
    },
    "icloud": {
        "host": "smtp.mail.me.com",
        "port": 587,
        "tls": "starttls",
        "max_raw_mb": 14,
        "help_url": "https://account.apple.com/",
    },
}


# ---------------------------------------------------------------------------
# Config & Secret Storage (No Plaintext Secrets)
# ---------------------------------------------------------------------------
def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        return {}
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg: Dict[str, Any]) -> None:
    # Defense in depth: strip any accidental secret keys before writing
    sanitized = {
        k: v
        for k, v in cfg.items()
        if not any(tok in k.lower() for tok in ("password", "secret", "token", "api_key"))
    }
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(sanitized, indent=2) + "\n", encoding="utf-8")


def read_keychain_secret(account: str) -> Optional[str]:
    system = platform.system()
    if system == "Darwin" and shutil.which("security"):
        proc = subprocess.run(
            ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", account, "-w"],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    elif system == "Linux" and shutil.which("secret-tool"):
        proc = subprocess.run(
            ["secret-tool", "lookup", "service", KEYCHAIN_SERVICE, "account", account],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    return None


def store_keychain_secret(account: str, secret: str) -> bool:
    system = platform.system()
    if system == "Darwin" and shutil.which("security"):
        proc = subprocess.run(
            [
                "security",
                "add-generic-password",
                "-U",
                "-s",
                KEYCHAIN_SERVICE,
                "-a",
                account,
                "-w",
                secret,
            ],
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0
    if system == "Linux" and shutil.which("secret-tool"):
        proc = subprocess.run(
            [
                "secret-tool",
                "store",
                "--label",
                f"md2kindle ({account})",
                "service",
                KEYCHAIN_SERVICE,
                "account",
                account,
            ],
            input=secret,
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0
    return False


def resolve_secret(env_var: str, keychain_account: str) -> Optional[str]:
    val = os.environ.get(env_var)
    if val:
        return val
    return read_keychain_secret(keychain_account)


# ---------------------------------------------------------------------------
# Delivery Helpers & Validation
# ---------------------------------------------------------------------------
@dataclass
class DeliveryResult:
    ok: bool
    adapter: str
    message: str


def check_kindle_prefix_similarity(from_email: str, to_email: str) -> Optional[str]:
    if "@" not in from_email or "@" not in to_email:
        return None
    from_local = from_email.split("@", 1)[0].lower()
    to_local = to_email.split("@", 1)[0].lower()
    if from_local == to_local:
        return (
            f"Note: '{from_email}' and '{to_email}' share the exact same prefix ('{from_local}'). "
            "Amazon often triggers manual 'Verify Request' emails when prefixes match. "
            "Tip: rename your Kindle email at amazon.com/mycd (e.g. "
            f"'{from_local}.pw@kindle.com')."
        )
    return None


def reveal_file(path: Path) -> None:
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", "-R", str(path)], check=False)
    elif system == "Windows":
        subprocess.run(["explorer", f"/select,{path}"], check=False)
    elif shutil.which("xdg-open"):
        subprocess.run(["xdg-open", str(path.parent)], check=False)


# ---------------------------------------------------------------------------
# Adapters
# ---------------------------------------------------------------------------
def deliver_web(epub_path: Path, dry_run: bool = False) -> DeliveryResult:
    size_mb = epub_path.stat().st_size / (1024 * 1024)
    if size_mb > 200:
        return DeliveryResult(False, "web", f"File is {size_mb:.1f} MB (Amazon Send-to-Kindle web limit is 200 MB).")
    if dry_run:
        return DeliveryResult(
            True,
            "web",
            f"[dry-run] Would open {SEND_TO_KINDLE_WEB_URL} and reveal {epub_path} ({size_mb:.2f} MB).",
        )
    webbrowser.open(SEND_TO_KINDLE_WEB_URL)
    reveal_file(epub_path)
    return DeliveryResult(
        True,
        "web",
        f"Opened {SEND_TO_KINDLE_WEB_URL} and revealed '{epub_path.name}'. Drag & drop it to send to your Kindle.",
    )


def deliver_app(epub_path: Path, dry_run: bool = False) -> DeliveryResult:
    if platform.system() != "Darwin":
        return DeliveryResult(False, "app", "The 'app' adapter requires macOS with 'Send to Kindle.app' installed.")
    app_path = Path("/Applications/Send to Kindle.app")
    if not app_path.exists():
        return DeliveryResult(False, "app", "macOS 'Send to Kindle.app' not found in /Applications. Use --method web or --method smtp.")
    if dry_run:
        return DeliveryResult(True, "app", f"[dry-run] Would launch Send to Kindle.app with {epub_path}.")
    subprocess.run(["open", "-a", "Send to Kindle", str(epub_path)], check=True)
    return DeliveryResult(True, "app", f"Opened '{epub_path.name}' in Send to Kindle.app.")


def deliver_mailapp(epub_path: Path, to_email: str, dry_run: bool = False) -> DeliveryResult:
    if platform.system() != "Darwin":
        return DeliveryResult(False, "mailapp", "The 'mailapp' adapter is only available on macOS.")
    if not to_email:
        return DeliveryResult(False, "mailapp", "Missing Kindle recipient email (--to or config 'to_email').")
    if dry_run:
        return DeliveryResult(True, "mailapp", f"[dry-run] Would open Mail.app draft to {to_email} with {epub_path.name}.")
    escaped_path = str(epub_path).replace("\\", "\\\\").replace('"', '\\"')
    escaped_to = to_email.replace('"', '\\"')
    escaped_subj = epub_path.stem.replace('"', '\\"')
    applescript = f'''
tell application "Mail"
    set newMessage to make new outgoing message with properties {{subject:"{escaped_subj}", visible:true}}
    tell newMessage
        make new to recipient at end of to recipients with properties {{address:"{escaped_to}"}}
        tell content
            make new attachment with properties {{file name:(POSIX file "{escaped_path}")}} at after the last paragraph
        end tell
    end tell
    activate
end tell
'''
    proc = subprocess.run(["osascript", "-e", applescript], capture_output=True, text=True)
    if proc.returncode != 0:
        return DeliveryResult(False, "mailapp", f"Mail.app AppleScript failed: {proc.stderr.strip()}")
    return DeliveryResult(True, "mailapp", f"Opened Mail.app draft to {to_email} with '{epub_path.name}' attached.")


def resolve_smtp_params(cfg: Dict[str, Any], provider_override: Optional[str]) -> Tuple[str, int, str, int]:
    provider = (provider_override or os.environ.get("KINDLE_SMTP_PROVIDER") or cfg.get("smtp_provider") or "gmail").lower()
    if provider in SMTP_PRESETS:
        p = SMTP_PRESETS[provider]
        return p["host"], int(p["port"]), p["tls"], int(p["max_raw_mb"])
    host = os.environ.get("KINDLE_SMTP_HOST") or cfg.get("smtp_host") or ""
    port = int(os.environ.get("KINDLE_SMTP_PORT") or cfg.get("smtp_port") or 465)
    tls = (os.environ.get("KINDLE_SMTP_TLS") or cfg.get("smtp_tls") or "ssl").lower()
    max_raw_mb = int(cfg.get("smtp_max_raw_mb") or 20)
    return host, port, tls, max_raw_mb


def deliver_smtp(
    epub_path: Path,
    cfg: Dict[str, Any],
    to_email: str,
    from_email: str,
    provider_override: Optional[str],
    dry_run: bool = False,
) -> DeliveryResult:
    if not to_email:
        return DeliveryResult(False, "smtp", "Missing Kindle email. Pass --to <addr>@kindle.com or run 'send_to_kindle.py setup'.")
    if not from_email:
        return DeliveryResult(False, "smtp", "Missing approved sender email. Pass --from-email or run 'send_to_kindle.py setup'.")

    host, port, tls_mode, max_raw_mb = resolve_smtp_params(cfg, provider_override)
    if not host:
        return DeliveryResult(False, "smtp", "Missing custom SMTP host (KINDLE_SMTP_HOST or config smtp_host).")

    size_mb = epub_path.stat().st_size / (1024 * 1024)
    if size_mb > max_raw_mb:
        return DeliveryResult(
            False,
            "smtp",
            f"EPUB is {size_mb:.1f} MB, which exceeds the safe raw attachment cap ({max_raw_mb} MB) for {host}. "
            "Use '--method web' (200 MB cap) instead.",
        )

    sim_warning = check_kindle_prefix_similarity(from_email, to_email)
    if sim_warning:
        print(sim_warning, file=sys.stderr)

    password = resolve_secret("KINDLE_SMTP_PASSWORD", "smtp_password")
    if dry_run:
        pw_state = "found" if password else "MISSING"
        return DeliveryResult(
            True,
            "smtp",
            f"[dry-run] Would email '{epub_path.name}' ({size_mb:.2f} MB) via {host}:{port} ({tls_mode}) "
            f"from {from_email} -> {to_email} (secret: {pw_state}).",
        )
    if not password:
        return DeliveryResult(
            False,
            "smtp",
            "SMTP password not found. Set KINDLE_SMTP_PASSWORD in environment or run 'send_to_kindle.py setup' to store it in OS Keychain.",
        )

    msg = EmailMessage()
    msg["From"] = from_email
    msg["To"] = to_email
    msg["Subject"] = epub_path.stem
    msg.set_content("Sent via md2kindle.")
    msg.add_attachment(
        epub_path.read_bytes(),
        maintype="application",
        subtype="epub+zip",
        filename=epub_path.name,
    )

    context = ssl.create_default_context()
    try:
        if tls_mode == "ssl":
            with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as server:
                server.login(from_email, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=30) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(from_email, password)
                server.send_message(msg)
    except Exception as exc:
        return DeliveryResult(False, "smtp", f"SMTP send failed: {exc}")

    return DeliveryResult(
        True,
        "smtp",
        f"Sent '{epub_path.name}' ({size_mb:.2f} MB) from {from_email} to {to_email} via {host}.",
    )


def deliver_resend(
    epub_path: Path,
    to_email: str,
    from_email: str,
    dry_run: bool = False,
) -> DeliveryResult:
    if not to_email or not from_email:
        return DeliveryResult(False, "resend", "Both --to (<user>@kindle.com) and --from-email (verified Resend domain) are required.")
    size_mb = epub_path.stat().st_size / (1024 * 1024)
    if size_mb > 29:
        return DeliveryResult(False, "resend", f"EPUB is {size_mb:.1f} MB (Resend safe raw attachment cap is ~29 MB). Use --method web.")

    api_key = resolve_secret("RESEND_API_KEY", "resend_api_key")
    if dry_run:
        key_state = "found" if api_key else "MISSING"
        return DeliveryResult(
            True,
            "resend",
            f"[dry-run] Would POST '{epub_path.name}' ({size_mb:.2f} MB) via Resend API from {from_email} -> {to_email} (key: {key_state}).",
        )
    if not api_key:
        return DeliveryResult(False, "resend", "RESEND_API_KEY not found in environment or OS Keychain.")

    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": epub_path.stem,
        "text": "Sent via md2kindle.",
        "attachments": [
            {
                "filename": epub_path.name,
                "content": base64.b64encode(epub_path.read_bytes()).decode("ascii"),
            }
        ],
    }
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "md2kindle/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            if 200 <= resp.status < 300:
                return DeliveryResult(True, "resend", f"Sent '{epub_path.name}' to {to_email} via Resend API.")
            return DeliveryResult(False, "resend", f"Resend API returned HTTP {resp.status}.")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return DeliveryResult(False, "resend", f"Resend API HTTP {exc.code}: {body}")
    except Exception as exc:
        return DeliveryResult(False, "resend", f"Resend request failed: {exc}")


# ---------------------------------------------------------------------------
# Subcommands: setup, test, status, send
# ---------------------------------------------------------------------------
def cmd_setup() -> int:
    print("md2kindle — Send-to-Kindle Setup (<2 minutes)")
    print("Choose default delivery mode:")
    print("  1) smtp    — Automated headless email to @kindle.com (recommended)")
    print("  2) web     — Zero-config browser handoff (amazon.com/sendtokindle, 200 MB cap)")
    print("  3) mailapp — macOS Mail.app draft with attachment (zero stored secrets)")
    print("  4) app     — macOS Send to Kindle.app")
    print("  5) resend  — Resend HTTPS API (requires verified custom domain)")
    choice = input("Mode [1]: ").strip() or "1"
    mode_map = {"1": "smtp", "2": "web", "3": "mailapp", "4": "app", "5": "resend"}
    mode = mode_map.get(choice, choice)

    cfg = load_config()
    cfg["delivery"] = mode

    if mode in ("smtp", "mailapp", "resend"):
        print(f"\nTip: Manage your Kindle address and Approved Senders at: {AMAZON_MYCD_URL}")
        print("     (Preferences -> Personal Document Settings)")
        cfg["to_email"] = input(f"Kindle email [{cfg.get('to_email', '')}]: ").strip() or cfg.get("to_email", "")

    if mode == "smtp":
        prov = input(f"SMTP provider (gmail/fastmail/icloud/custom) [{cfg.get('smtp_provider', 'gmail')}]: ").strip().lower() or cfg.get("smtp_provider", "gmail")
        cfg["smtp_provider"] = prov
        if prov in SMTP_PRESETS:
            print(f"Create an App Password at: {SMTP_PRESETS[prov]['help_url']}")
        else:
            cfg["smtp_host"] = input(f"SMTP host [{cfg.get('smtp_host', '')}]: ").strip() or cfg.get("smtp_host", "")
            cfg["smtp_port"] = int(input(f"SMTP port [{cfg.get('smtp_port', 465)}]: ").strip() or cfg.get("smtp_port", 465))
            cfg["smtp_tls"] = input(f"TLS mode (ssl/starttls) [{cfg.get('smtp_tls', 'ssl')}]: ").strip() or cfg.get("smtp_tls", "ssl")
        cfg["from_email"] = input(f"Approved sender email [{cfg.get('from_email', '')}]: ").strip() or cfg.get("from_email", "")
        sim_warn = check_kindle_prefix_similarity(cfg["from_email"], cfg["to_email"])
        if sim_warn:
            print("\n" + sim_warn)
        pw = getpass.getpass("SMTP App Password (stored in OS Keychain, never config.json; Enter to skip): ")
        if pw:
            if store_keychain_secret("smtp_password", pw):
                print("Stored SMTP password securely in OS Keychain.")
            else:
                print("OS Keychain unavailable. Export it in your shell instead:")
                print('  export KINDLE_SMTP_PASSWORD="<your-app-password>"')

    elif mode == "resend":
        cfg["from_email"] = input(f"Verified Resend sender email [{cfg.get('from_email', '')}]: ").strip() or cfg.get("from_email", "")
        key = getpass.getpass("Resend API Key (stored in OS Keychain; Enter to skip): ")
        if key:
            if store_keychain_secret("resend_api_key", key):
                print("Stored Resend API key securely in OS Keychain.")
            else:
                print('Export in shell: export RESEND_API_KEY="<your-key>"')

    save_config(cfg)
    print(f"\nSaved non-secret config to {CONFIG_FILE}")
    return 0


def cmd_test() -> int:
    cfg = load_config()
    mode = cfg.get("delivery", "web")
    if mode != "smtp":
        print(f"Configured mode is '{mode}' (no SMTP login test required).")
        return 0
    from_email = os.environ.get("KINDLE_FROM_EMAIL") or cfg.get("from_email", "")
    host, port, tls_mode, _ = resolve_smtp_params(cfg, None)
    password = resolve_secret("KINDLE_SMTP_PASSWORD", "smtp_password")
    if not (host and from_email and password):
        print("SMTP config incomplete (need host, from_email, and KINDLE_SMTP_PASSWORD or Keychain entry).", file=sys.stderr)
        return 1
    ctx = ssl.create_default_context()
    try:
        if tls_mode == "ssl":
            with smtplib.SMTP_SSL(host, port, context=ctx, timeout=15) as server:
                server.login(from_email, password)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.ehlo()
                server.starttls(context=ctx)
                server.ehlo()
                server.login(from_email, password)
        print(f"SMTP login succeeded for {from_email} @ {host}:{port} ({tls_mode}).")
        return 0
    except Exception as exc:
        print(f"SMTP login failed: {exc}", file=sys.stderr)
        return 1


def cmd_status() -> int:
    cfg = load_config()
    smtp_pw = "configured" if resolve_secret("KINDLE_SMTP_PASSWORD", "smtp_password") else "not set"
    resend_key = "configured" if resolve_secret("RESEND_API_KEY", "resend_api_key") else "not set"
    status = {
        "config_file": str(CONFIG_FILE),
        "default_delivery": cfg.get("delivery", "web"),
        "to_email": os.environ.get("KINDLE_TO_EMAIL") or cfg.get("to_email", ""),
        "from_email": os.environ.get("KINDLE_FROM_EMAIL") or cfg.get("from_email", ""),
        "smtp_provider": os.environ.get("KINDLE_SMTP_PROVIDER") or cfg.get("smtp_provider", "gmail"),
        "smtp_password": smtp_pw,
        "resend_api_key": resend_key,
        "macos_send_to_kindle_app": Path("/Applications/Send to Kindle.app").exists() if platform.system() == "Darwin" else False,
    }
    print(json.dumps(status, indent=2))
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    epub_path = Path(args.epub).expanduser().resolve()
    if not epub_path.exists() or not epub_path.is_file():
        print(f"Error: EPUB file not found: {args.epub}", file=sys.stderr)
        return 2
    if epub_path.suffix.lower() != ".epub":
        print(f"Warning: '{epub_path.name}' does not end with .epub.", file=sys.stderr)

    cfg = load_config()
    to_email = args.to or os.environ.get("KINDLE_TO_EMAIL") or cfg.get("to_email", "")
    from_email = args.from_email or os.environ.get("KINDLE_FROM_EMAIL") or cfg.get("from_email", "")

    method = args.method
    if method == "auto":
        method = cfg.get("delivery") or ("smtp" if (to_email and from_email and resolve_secret("KINDLE_SMTP_PASSWORD", "smtp_password")) else "web")

    if method == "web":
        res = deliver_web(epub_path, dry_run=args.dry_run)
    elif method == "app":
        res = deliver_app(epub_path, dry_run=args.dry_run)
    elif method == "mailapp":
        res = deliver_mailapp(epub_path, to_email=to_email, dry_run=args.dry_run)
    elif method == "smtp":
        res = deliver_smtp(epub_path, cfg, to_email=to_email, from_email=from_email, provider_override=args.provider, dry_run=args.dry_run)
    elif method == "resend":
        res = deliver_resend(epub_path, to_email=to_email, from_email=from_email, dry_run=args.dry_run)
    else:
        print(f"Error: Unknown delivery method '{method}'.", file=sys.stderr)
        return 2

    stream = sys.stdout if res.ok else sys.stderr
    print(res.message, file=stream)
    return 0 if res.ok else 1


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="send_to_kindle.py",
        description="Optional EPUB delivery to Kindle Paperwhite (web, smtp, app, mailapp, resend).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_send = sub.add_parser("send", help="Deliver an EPUB file to Kindle.")
    p_send.add_argument("epub", help="Path to the .epub file.")
    p_send.add_argument("--method", choices=["auto", "web", "smtp", "app", "mailapp", "resend"], default="auto")
    p_send.add_argument("--to", help="Kindle email address (e.g. user.pw@kindle.com).")
    p_send.add_argument("--from-email", help="Approved sender email address.")
    p_send.add_argument("--provider", choices=["gmail", "fastmail", "icloud", "custom"], help="SMTP preset override.")
    p_send.add_argument("--dry-run", action="store_true", help="Validate config and print planned action without sending.")

    sub.add_parser("setup", help="Interactive <2-minute Kindle delivery setup.")
    sub.add_parser("test", help="Verify SMTP authentication without sending an email.")
    sub.add_parser("status", help="Show current non-secret configuration and available adapters.")

    args = parser.parse_args(argv)
    if args.command == "setup":
        return cmd_setup()
    if args.command == "test":
        return cmd_test()
    if args.command == "status":
        return cmd_status()
    return cmd_send(args)


if __name__ == "__main__":
    raise SystemExit(main())

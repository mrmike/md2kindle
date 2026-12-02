# AGENTS.md — Repository Guide for AI Coding Agents

This file gives AI coding agents working inside `md2kindle` the architectural rules, invariants, and verification commands needed to make safe changes.

## Project Overview

`md2kindle` is an Apache-2.0 open-source collection of cross-agent skills and plugin manifests for:
1. **`skills/md-to-epub/`** — Converting Markdown files/folders into Kindle Paperwhite–optimized, Send-to-Kindle–valid EPUB 3 e-books.
2. **`skills/send-to-kindle/`** — Optionally delivering `.epub` files to Kindle via ToS-compliant adapters (`web`, `smtp`, `app`, `mailapp`, `resend`).

## Non-Negotiable Invariants

1. **Zero required runtime dependencies in core scripts**
   - `skills/md-to-epub/scripts/md_to_epub.py` and `skills/send-to-kindle/scripts/send_to_kindle.py` **must** run cleanly using only the **Python 3.9+ standard library**.
   - Optional enhancements (e.g., `Pillow`, `latex2mathml`, local `mmdc`/`merman-cli`) must always degrade gracefully when absent.
2. **Single source of truth for skills**
   - Keep all skill instructions, scripts, and references under `skills/<skill-name>/`.
   - Never duplicate skill files into `.claude-plugin/`, `.antigravity-plugin/`, `.agents/`, or other tool folders—keep those as thin manifest shims pointing to `skills/`.
   - Every `SKILL.md` folder name must exactly match its YAML frontmatter `name` field (lowercase alphanumeric + hyphens).
3. **Strict Amazon Send-to-Kindle (KFX) EPUB 3 compliance**
   - `mimetype` must be the very first ZIP entry, stored uncompressed (`ZIP_STORED`), with `extra = b""` and exact bytes `b"application/epub+zip"`.
   - Every `.xml`, `.opf`, `.ncx`, and `.xhtml` file must be well-formed UTF-8 without BOM, with no named HTML entities (`&nbsp;` is forbidden; use `&#160;`).
   - Always emit both EPUB 3 `nav.xhtml` and EPUB 2 `toc.ncx`.
   - Never hardcode `color`, `background-color`, `font-family`, or fixed `line-height` on `body`/`p` in EPUB CSS (breaks Kindle Dark Mode and reader font controls).
   - Strip `<menclose>` from any generated MathML (prevents Amazon KFX Error E016).
4. **Secret safety in `send-to-kindle`**
   - Never accept passwords or API keys as CLI flags.
   - Never persist secrets in `~/.config/md2kindle/config.json` or any repo file; read only from environment variables (`KINDLE_SMTP_PASSWORD`, `RESEND_API_KEY`) or OS Keychain.
5. **License consistency**
   - Repository license is **Apache-2.0**. Keep `LICENSE`, `plugin.json`, `.claude-plugin/plugin.json`, and all `SKILL.md` frontmatter `license` fields in sync.

## Key Paths

- `skills/md-to-epub/` — Core Markdown → EPUB 3 skill (`SKILL.md`, `scripts/md_to_epub.py`, `references/kindle-epub-guide.md`, `agents/openai.yaml`).
- `skills/send-to-kindle/` — Optional delivery skill (`SKILL.md`, `scripts/send_to_kindle.py`, `references/delivery-setup.md`, `agents/openai.yaml`).
- `plugin.json`, `.claude-plugin/`, `.antigravity-plugin/`, `.agents/plugins/`, `gemini-extension.json` — Cross-agent plugin manifests.
- `chatgpt/CUSTOM_GPT_INSTRUCTIONS.md` — Web ChatGPT / Code Interpreter setup instructions.
- `assets/logo.svg` — Project logo used in `README.md`.
- `tests/` — Standard library `unittest` suite (`test_md_to_epub.py`, `test_send_to_kindle.py`, `test_manifests.py`).

## Verification Before Finishing Any Change

Run the full test suite and verify exit code `0`:

```bash
python3 -m unittest discover -s tests -v
```

When changing EPUB generation, also run an end-to-end conversion with validation enabled:

```bash
python3 skills/md-to-epub/scripts/md_to_epub.py README.md -o /tmp/readme_test.epub --offline
```

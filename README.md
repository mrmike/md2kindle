<p align="center">
  <img src="./assets/logo.svg" alt="md2kindle — Kindle logo" width="640" />
</p>

<p align="center">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-111827.svg" alt="License: Apache 2.0" /></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B_stdlib-3776AB.svg" alt="Python 3.9+ stdlib" />
  <img src="https://img.shields.io/badge/Dependencies-Zero-16a34a.svg" alt="Zero dependencies" />
  <img src="https://img.shields.io/badge/Standard-Agent_Skills-6366f1.svg" alt="Agent Skills Open Standard" />
</p>

Cross-agent AI skills & plugins for converting Markdown documents into **Kindle-optimized EPUB 3 e-books** (`md-to-epub`) and **optionally delivering them to Kindle** (`send-to-kindle`).

Built once on the **Agent Skills Open Standard** (`SKILL.md`) with thin native manifests so a single repository works across **Antigravity (AGY)**, **Claude Code**, **OpenAI Codex**, **ChatGPT**, **Gemini CLI**, **Cursor**, and **`skills.sh`**.

---

## Why md2kindle?

- **Zero required dependencies**: Both skills run on Python 3.9+ standard library alone—no `pip install`, no `node_modules`, and no broken virtualenvs inside sandboxed AI agent shells.
- **Kindle & Send-to-Kindle (KFX) compliant across all Kindle displays**:
  - Uncompressed `mimetype` entry first with empty extra header, strict UTF-8 XML (no BOM, no `&nbsp;`), and dual `nav.xhtml` + `toc.ncx` navigation for Kindle's *Go To → Table of Contents*.
  - **Responsive Kindle screen-size profiles**: Defaults to 7" 300 PPI (`standard`, 1264×1680) with `compact` (6" class) and `large` (10"+ class) presets (`--screen-size compact|standard|large`) to adapt wide-table card reflow (`--table-mode auto|cards|table`), Mermaid diagram width, and optional image downscaling across all Kindles.
  - **Dark-Mode & font-slider safe CSS**: Never hardcodes body text color, background, or font family.
  - **Rich Markdown**: YAML frontmatter, automatic chapter splitting on H1/H2, GitHub Alerts (`[!NOTE]` / `[!WARNING]` / ...), Kindle pop-up footnotes (`noteref`/`footnote`), task lists, local image embedding, optional LaTeX → MathML (stripping `<menclose>` to avoid Amazon KFX Error E016), and Mermaid rendering (`mmdc`/`merman-cli` → Kroki POST → `mermaid.ink` → clean code fallback).
  - **Built-in self-validator** runs automatically on every generated `.epub`.
- **Optional, ToS-safe Kindle delivery (`send-to-kindle`)**:
  - `web` — zero-config handoff opening `amazon.com/sendtokindle` + revealing the file (200 MB cap).
  - `smtp` — automated headless email to `@kindle.com` with Gmail / Fastmail / iCloud / custom presets, attachment size preflight checks, and Amazon prefix-similarity warnings.
  - `app` / `mailapp` — macOS *Send to Kindle.app* or pre-filled *Mail.app* draft (zero stored secrets).
  - `resend` — HTTPS API delivery for CI or blocked SMTP ports.
  - Secrets are **never** stored in config files or passed via CLI flags (environment variables or OS Keychain only).

---

## Included Skills

| Skill | Required? | Purpose |
|---|---|---|
| [`skills/md-to-epub`](./skills/md-to-epub/SKILL.md) | Core | Convert `.md` file(s) or folders into validated Kindle EPUB 3 |
| [`skills/send-to-kindle`](./skills/send-to-kindle/SKILL.md) | Optional | Deliver `.epub` files to Kindle via `web`, `smtp`, `app`, `mailapp`, or `resend` |

---

## Installation

### Universal (`npx skills add` — AGY, Claude Code, Codex, Cursor, Gemini CLI, etc.)
```bash
# Install both skills
npx skills add mrmike/md2kindle

# Or install Markdown-to-EPUB only (without Send-to-Kindle)
npx skills add mrmike/md2kindle --skill md-to-epub
```

### Antigravity (AGY)
```bash
agy plugin install https://github.com/mrmike/md2kindle
# Or link skills locally:
./scripts/install.sh --target agy
```

### Claude Code
```bash
/plugin marketplace add mrmike/md2kindle
/plugin install md2kindle@md2kindle-marketplace
```

### OpenAI Codex CLI
```bash
npx skills add mrmike/md2kindle
# Or clone and link into ~/.agents/skills:
./scripts/install.sh --target codex
```

### ChatGPT (Web / Custom GPT)
Upload `skills/md-to-epub/scripts/md_to_epub.py` to a Custom GPT with Code Interpreter enabled—see [`chatgpt/CUSTOM_GPT_INSTRUCTIONS.md`](./chatgpt/CUSTOM_GPT_INSTRUCTIONS.md).

### Gemini CLI
```bash
gemini skills install https://github.com/mrmike/md2kindle.git
# Or install as an extension:
gemini extensions install https://github.com/mrmike/md2kindle
```

### Local Manual Installer (Any Agent)
```bash
git clone https://github.com/mrmike/md2kindle.git
cd md2kindle
./scripts/install.sh --target all       # or agents | agy | claude | gemini | cursor | codex
./scripts/install.sh --no-send          # install md-to-epub only
```

---

## How to Use

### 1. Ask Your AI Agent Naturally
Once installed, just prompt your agent (AGY, Claude Code, Codex, Cursor, Gemini CLI):

- *"Convert `docs/architecture.md` to a Kindle EPUB."*
- *"Package all Markdown files in `docs/` into an offline EPUB called `handbook.epub` with wide tables formatted as cards."*
- *"Convert this spec to EPUB and send it to my Kindle."*

### 2. Direct CLI — Markdown to Kindle EPUB 3
```bash
# Convert a single Markdown file (defaults to 7" 300 PPI standard profile; auto-validates EPUB 3 + KFX)
python3 skills/md-to-epub/scripts/md_to_epub.py spec.md -o spec.epub

# Private docs folder (offline Mermaid fallback), custom metadata, auto code wrap for screen size
python3 skills/md-to-epub/scripts/md_to_epub.py docs/ -o handbook.epub \
  --title "Engineering Handbook" \
  --author "Your Team" \
  --offline \
  --code-wrap auto

# Target a compact 6" or large 10"+ Kindle screen, add a cover image, and force stacked cards
python3 skills/md-to-epub/scripts/md_to_epub.py spec.md -o spec.epub \
  --screen-size compact \
  --cover cover.jpg \
  --table-mode cards
```

### 3. Direct CLI — Optional Send to Kindle
```bash
# Zero-config browser handoff (opens amazon.com/sendtokindle + reveals file; 200 MB cap)
python3 skills/send-to-kindle/scripts/send_to_kindle.py send spec.epub --method web

# 90-second interactive setup for automated SMTP email to @kindle.com
python3 skills/send-to-kindle/scripts/send_to_kindle.py setup
python3 skills/send-to-kindle/scripts/send_to_kindle.py test

# Dry-run first, then send
python3 skills/send-to-kindle/scripts/send_to_kindle.py send spec.epub --dry-run
python3 skills/send-to-kindle/scripts/send_to_kindle.py send spec.epub
```

See [`skills/send-to-kindle/references/delivery-setup.md`](./skills/send-to-kindle/references/delivery-setup.md) for Gmail / Fastmail / iCloud / Resend setup and the Amazon `@kindle.com` prefix tip.

---

## Repository Structure

```text
md2kindle/
├── AGENTS.md                        # Contributor & AI-agent repository rules
├── assets/
│   └── logo.svg                     # Kindle project logo
├── skills/
│   ├── md-to-epub/                  # Core skill (Agent Skills Open Standard)
│   │   ├── SKILL.md
│   │   ├── scripts/md_to_epub.py
│   │   ├── references/kindle-epub-guide.md
│   │   └── agents/openai.yaml
│   └── send-to-kindle/              # Optional delivery skill
│       ├── SKILL.md
│       ├── scripts/send_to_kindle.py
│       ├── references/delivery-setup.md
│       └── agents/openai.yaml
├── .claude-plugin/                  # Claude Code plugin + marketplace
├── .antigravity-plugin/             # Antigravity (AGY) native plugin manifest
├── .agents/plugins/                 # Codex/ChatGPT repo marketplace
├── plugin.json                      # Open Agent Plugins 1.0.0 (OpenAI + Cursor)
├── gemini-extension.json            # Gemini CLI extension manifest
├── chatgpt/                         # Custom GPT Code Interpreter instructions
├── scripts/install.sh               # Local symlink/copy installer
└── tests/                           # Unit & integration tests
```

---

## Development & Tests

```bash
python3 -m unittest discover -s tests -v
```

See [AGENTS.md](./AGENTS.md) and [CONTRIBUTING.md](./CONTRIBUTING.md) for guidelines.

## License

Licensed under the **Apache License, Version 2.0** — see [LICENSE](./LICENSE) for details.

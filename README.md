# md2kindle

Cross-agent AI skills & plugins for converting Markdown documents into **Kindle Paperwhite–optimized EPUB 3 e-books** (`md-to-epub`) and **optionally sending them to Kindle** (`send-to-kindle`).

Built on the **Agent Skills Open Standard** (`SKILL.md`) with thin native plugin manifests so one repository installs cleanly into **Antigravity (AGY)**, **Claude Code**, **OpenAI Codex**, **ChatGPT**, **Gemini CLI**, **Cursor**, and **`skills.sh`**.

## Why md2kindle?

- **Zero required dependencies**: Both skills run on Python 3.9+ standard library alone—no `pip install`, no `node_modules`, no broken venvs inside agent sandboxes.
- **Kindle Paperwhite & Send-to-Kindle (KFX) compliant**:
  - Uncompressed `mimetype` entry first in archive, strict UTF-8 XML (no BOM, no `&nbsp;`), dual `nav.xhtml` + `toc.ncx` navigation.
  - **Narrow-screen table reflow**: Wide 4+ column tables automatically convert into readable stacked key-value cards on 6.8"–7" E-Ink displays (`--table-mode auto|cards|table`).
  - **Dark-Mode & font-slider safe CSS**: Never hardcodes body colors, backgrounds, or fonts.
  - **Rich Markdown**: YAML frontmatter, chapter splitting on H1/H2, GitHub Alerts (`[!NOTE]`/`[!WARNING]`/...), Kindle pop-up footnotes, task lists, local images, optional LaTeX → MathML (stripping `<menclose>` to avoid KFX Error E016), and Mermaid diagram rendering (`mmdc`/`merman-cli` → Kroki POST → `mermaid.ink` → clean code fallback).
  - **Built-in self-validator** runs automatically on every generated `.epub`.
- **Optional, ToS-safe Kindle delivery (`send-to-kindle`)**:
  - `web` — zero-config handoff opening `amazon.com/sendtokindle` + revealing file (200 MB cap).
  - `smtp` — automated headless email to `@kindle.com` with Gmail / Fastmail / iCloud / custom presets and size preflight checks.
  - `app` / `mailapp` — macOS Send to Kindle.app or pre-filled Mail.app draft (zero stored secrets).
  - `resend` — HTTPS API delivery for CI or blocked SMTP ports.
  - Secrets are **never** stored in config files or passed as CLI flags (env vars or OS Keychain only).

---

## Included Skills

| Skill | Required? | Purpose |
|---|---|---|
| [`skills/md-to-epub`](./skills/md-to-epub/SKILL.md) | Core | Convert `.md` file(s) or folders into validated Kindle Paperwhite EPUB 3 |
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
# Or install skills locally via scripts/install.sh --target agy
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

## Direct CLI Usage

### 1. Convert Markdown to Kindle EPUB 3
```bash
python3 skills/md-to-epub/scripts/md_to_epub.py spec.md -o spec.epub

# Private doc (offline Mermaid fallback), custom title, strict 48-char code wrap
python3 skills/md-to-epub/scripts/md_to_epub.py docs/ -o handbook.epub \
  --title "Engineering Handbook" \
  --offline \
  --code-wrap 48
```

### 2. Optionally Send to Kindle
```bash
# Zero-config browser handoff (200 MB cap)
python3 skills/send-to-kindle/scripts/send_to_kindle.py send spec.epub --method web

# 90-second interactive setup for automated SMTP email to @kindle.com
python3 skills/send-to-kindle/scripts/send_to_kindle.py setup
python3 skills/send-to-kindle/scripts/send_to_kindle.py test

# Dry-run then send
python3 skills/send-to-kindle/scripts/send_to_kindle.py send spec.epub --dry-run
python3 skills/send-to-kindle/scripts/send_to_kindle.py send spec.epub
```

---

## Repository Structure

```text
md2kindle/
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

## Development & Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](./LICENSE).

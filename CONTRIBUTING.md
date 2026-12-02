# Contributing to md2kindle

Contributions are welcome! `md2kindle` is designed to stay lightweight, dependency-minimal, and compatible across AI agent ecosystems.

## Design Principles

1. **Zero required runtime dependencies in core scripts**: Both `skills/md-to-epub/scripts/md_to_epub.py` and `skills/send-to-kindle/scripts/send_to_kindle.py` must run cleanly with Python 3.9+ standard library alone so they work inside restricted agent sandboxes.
2. **Single source of truth for skills**: All skill definitions live under `skills/<skill-name>/`. Platform manifests (`.claude-plugin/`, `plugin.json`, `.antigravity-plugin/`, `gemini-extension.json`) are thin shims pointing to `skills/`.
3. **Strict Send-to-Kindle compliance**: Every generated EPUB must keep `mimetype` uncompressed as the first ZIP entry, emit well-formed UTF-8 XHTML (no named HTML entities like `&nbsp;`), include both `nav.xhtml` and `toc.ncx`, and avoid hardcoded body colors/fonts that break Kindle Dark Mode.
4. **Never leak secrets**: Delivery credentials must only come from environment variables or OS Keychain — never CLI flags or plaintext config files.

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## Validating Agent Manifests

- Verify JSON validity across all manifest files (`python3 -m unittest tests/test_manifests.py`).
- If Claude Code is installed: `claude plugin validate .`
- If EPUBCheck is installed: `epubcheck path/to/output.epub`

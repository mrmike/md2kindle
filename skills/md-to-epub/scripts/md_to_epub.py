#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""
md_to_epub.py — Convert Markdown file(s) into a Kindle & Send-to-Kindle
optimized EPUB 3 e-book.

Zero required third-party dependencies (runs cleanly on Python 3.9+ stdlib alone).
Optionally leverages local `mmdc` / `merman-cli` for offline Mermaid rendering,
`Pillow` for transparent-PNG flattening and screen-fit image downscaling, and
`latex2mathml` for LaTeX -> MathML if installed in the active Python environment.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import html
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

try:
    from PIL import Image as PILImage  # type: ignore
except ImportError:
    PILImage = None

try:
    import latex2mathml.converter as l2m  # type: ignore
except ImportError:
    l2m = None


# ---------------------------------------------------------------------------
# Kindle & Dark-Mode–Safe CSS
# ---------------------------------------------------------------------------
# Note: Intentionally avoids hardcoding `color`, `background-color`,
# `font-family`, or fixed `line-height` on `body`/`p` so Kindle Dark Mode,
# custom fonts, and reader font-size/margin controls work across all Kindles.
KINDLE_CSS = """\
body {
  margin: 0;
  padding: 0;
}

h1 {
  font-size: 1.55em;
  line-height: 1.2;
  margin: 0.4em 0 0.7em 0;
  padding-bottom: 0.3em;
  border-bottom: 2px solid currentColor;
  page-break-after: avoid;
  break-after: avoid;
}

h2 {
  font-size: 1.25em;
  line-height: 1.25;
  margin: 1.3em 0 0.45em 0;
  page-break-after: avoid;
  break-after: avoid;
}

h3 {
  font-size: 1.08em;
  line-height: 1.25;
  margin: 1.05em 0 0.35em 0;
  page-break-after: avoid;
  break-after: avoid;
}

h4, h5, h6 {
  font-size: 1.0em;
  margin: 0.9em 0 0.3em 0;
  page-break-after: avoid;
  break-after: avoid;
}

p {
  margin: 0 0 0.75em 0;
  text-align: left;
  widows: 2;
  orphans: 2;
}

ul, ol {
  margin: 0.3em 0 0.85em 0;
  padding-left: 1.35em;
}

li {
  margin-bottom: 0.35em;
  widows: 2;
  orphans: 2;
}

hr {
  border: 0;
  border-top: 1px solid #777777;
  margin: 1.2em 0;
}

blockquote {
  margin: 0.75em 0 0.95em 0;
  padding: 0.25em 0 0.25em 0.9em;
  border-left: 3px solid #666666;
  font-style: italic;
}

code {
  font-family: monospace;
  font-size: 0.86em;
  padding: 0.05em 0.2em;
  border: 1px solid #999999;
}

pre {
  font-family: monospace;
  font-size: 0.78em;
  line-height: 1.38;
  border: 1px solid #888888;
  border-left: 3px solid currentColor;
  padding: 0.6em 0.75em;
  margin: 0.75em 0 1em 0;
  white-space: pre-wrap;
  word-wrap: break-word;
  overflow-wrap: break-word;
  page-break-inside: avoid;
  break-inside: avoid;
}

pre code {
  border: 0;
  padding: 0;
  font-size: 1em;
}

.callout {
  border: 1px solid #777777;
  border-left: 4px solid currentColor;
  padding: 0.65em 0.85em;
  margin: 0.8em 0 1.05em 0;
  page-break-inside: avoid;
  break-inside: avoid;
}

.callout-title {
  font-weight: bold;
  text-transform: uppercase;
  font-size: 0.84em;
  letter-spacing: 0.04em;
  margin-bottom: 0.35em;
}

/* Native compact tables */
table {
  width: 100%;
  table-layout: auto;
  border-collapse: collapse;
  margin: 0.8em 0 1.05em 0;
  font-size: 0.9em;
}

th, td {
  border: 1px solid #777777;
  padding: 0.4em 0.5em;
  text-align: left;
  vertical-align: top;
  word-wrap: break-word;
  overflow-wrap: break-word;
}

th {
  font-weight: bold;
  border-bottom: 2px solid currentColor;
}

/* Stacked key-value cards for wide tables on Kindle displays */
.kv-card {
  border: 1px solid #888888;
  border-left: 4px solid currentColor;
  padding: 0.55em 0.75em;
  margin: 0 0 0.7em 0;
  page-break-inside: avoid;
  break-inside: avoid;
}

.kv-title {
  font-weight: bold;
  font-size: 0.96em;
  margin-bottom: 0.3em;
}

.kv-row {
  margin: 0 0 0.28em 0;
  font-size: 0.93em;
}

.kv-key {
  font-weight: bold;
}

figure {
  margin: 0.8em 0 1.1em 0;
  padding: 0;
  text-align: center;
  page-break-inside: avoid;
  break-inside: avoid;
}

figure img, p img {
  max-width: 100%;
  height: auto;
  display: block;
  margin: 0 auto;
}

figcaption {
  font-size: 0.84em;
  font-style: italic;
  margin-top: 0.4em;
  text-align: center;
}

.footnotes {
  margin-top: 1.5em;
  padding-top: 0.75em;
  border-top: 1px solid #777777;
  font-size: 0.88em;
}

.title-page {
  margin-top: 18%;
  text-align: left;
}

.title-page h1 {
  font-size: 1.9em;
  border-bottom: 3px solid currentColor;
  padding-bottom: 0.4em;
}

.title-subtitle {
  font-size: 1.15em;
  margin: 0.6em 0 1.2em 0;
  font-style: italic;
}

.title-meta {
  font-size: 0.92em;
  margin-top: 2em;
}

.cover-page {
  text-align: center;
  margin: 0;
  padding: 0;
}

.cover-page img {
  max-width: 100%;
  max-height: 100%;
  height: auto;
}

.mermaid-note {
  font-size: 0.82em;
  font-style: italic;
  margin-top: -0.6em;
  margin-bottom: 0.9em;
}
"""


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------
@dataclass
class Asset:
    href: str          # e.g. "images/img_001.png"
    media_type: str
    data: bytes
    item_id: str


@dataclass
class Chapter:
    cid: str
    title: str
    body_html: str
    footnotes: List[Tuple[str, str, str]] = field(default_factory=list)


@dataclass
class BookMeta:
    title: str = "Untitled Document"
    subtitle: str = ""
    author: str = "Markdown to Kindle"
    language: str = "en"
    description: str = ""


@dataclass(frozen=True)
class ScreenProfile:
    """Generic Kindle screen-size class parameters (model-agnostic)."""

    name: str
    max_image_width: int
    max_image_height: int
    table_max_cols: int
    table_max_row_chars: int
    recommended_code_wrap: int


# Default (`standard`) targets 7" 300 PPI Kindle screens (1264x1680) while
# `compact` (6" class) and `large` (10"+ class) cover smaller and larger Kindles.
SCREEN_PROFILES: Dict[str, ScreenProfile] = {
    "compact": ScreenProfile(
        name="compact",
        max_image_width=1072,
        max_image_height=1448,
        table_max_cols=3,
        table_max_row_chars=80,
        recommended_code_wrap=42,
    ),
    "standard": ScreenProfile(
        name="standard",
        max_image_width=1264,
        max_image_height=1680,
        table_max_cols=3,
        table_max_row_chars=105,
        recommended_code_wrap=52,
    ),
    "large": ScreenProfile(
        name="large",
        max_image_width=1860,
        max_image_height=2480,
        table_max_cols=5,
        table_max_row_chars=160,
        recommended_code_wrap=74,
    ),
}
DEFAULT_SCREEN_SIZE = "standard"


def resolve_screen_profile(screen_size: str = DEFAULT_SCREEN_SIZE) -> ScreenProfile:
    key = (screen_size or DEFAULT_SCREEN_SIZE).strip().lower()
    if key not in SCREEN_PROFILES:
        valid = ", ".join(SCREEN_PROFILES.keys())
        raise ValueError(f"Unknown screen size '{screen_size}'. Expected one of: {valid}.")
    return SCREEN_PROFILES[key]


def resolve_code_wrap(code_wrap: Union[int, str], profile: ScreenProfile) -> int:
    if isinstance(code_wrap, str):
        val = code_wrap.strip().lower()
        if val == "auto":
            return profile.recommended_code_wrap
        parsed = int(val)
        if parsed < 0:
            raise ValueError("--code-wrap must be >= 0 or 'auto'.")
        return parsed
    if code_wrap < 0:
        raise ValueError("code_wrap must be >= 0.")
    return code_wrap


# ---------------------------------------------------------------------------
# Helpers: XML, Frontmatter, Image Handling, Mermaid Rendering, MathML
# ---------------------------------------------------------------------------
def xml_escape(text: str) -> str:
    return html.escape(text, quote=True)


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s or "section"


def parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    """Extract simple YAML frontmatter if present at top of file."""
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return {}, text
    lines = text.splitlines()
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return {}, text
    meta: Dict[str, str] = {}
    for line in lines[1:end_idx]:
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip().lower()
            v = v.strip().strip('"').strip("'")
            if k and v:
                meta[k] = v
    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def flatten_png_if_possible(data: bytes) -> bytes:
    """Flatten transparent PNGs onto solid white so Kindle doesn't render black boxes."""
    if PILImage is None:
        return data
    try:
        from io import BytesIO

        img = PILImage.open(BytesIO(data))
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            bg = PILImage.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[3])
            out = BytesIO()
            bg.save(out, format="PNG", optimize=True)
            return out.getvalue()
    except Exception:
        pass
    return data


def optimize_image_for_kindle(
    data: bytes, ext: str, max_width: int, max_height: int
) -> bytes:
    """Flatten PNG transparency and proportionally downscale oversized images when Pillow is available."""
    fmt = ext.lstrip(".").lower()
    if PILImage is None or fmt not in ("png", "jpg", "jpeg"):
        return data
    try:
        from io import BytesIO

        img = PILImage.open(BytesIO(data))
        changed = False

        if fmt == "png" and (
            img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
        ):
            bg = PILImage.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[3])
            img = bg
            changed = True

        if img.width > max_width or img.height > max_height:
            resample = (
                getattr(PILImage, "Resampling", PILImage).LANCZOS
                if hasattr(PILImage, "Resampling") or hasattr(PILImage, "LANCZOS")
                else 1
            )
            img.thumbnail((max_width, max_height), resample)
            changed = True

        if not changed:
            return data

        out = BytesIO()
        if fmt == "png":
            img.save(out, format="PNG", optimize=True)
        else:
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            img.save(out, format="JPEG", quality=88, optimize=True)
        return out.getvalue()
    except Exception:
        return flatten_png_if_possible(data) if fmt == "png" else data


def latex_to_kindle_mathml(expr: str, display: bool = False) -> Optional[str]:
    """Convert LaTeX to Kindle-safe Presentation MathML (stripping <menclose> and annotations)."""
    if l2m is None:
        return None
    try:
        raw = l2m.convert(expr)
        # Kindle KFX bug: <menclose> forces entire book into fixed-layout mode (E016)
        raw = re.sub(r"</?menclose[^>]*>", "", raw)
        # Strip TeX annotations to avoid duplicate output
        raw = re.sub(r"<annotation[^>]*>.*?</annotation>", "", raw, flags=re.DOTALL)
        # Strip fixed mathcolor/mathbackground attributes that break Dark Mode
        raw = re.sub(r'\s+(mathcolor|mathbackground)="[^"]*"', "", raw)
        if display and 'display="block"' not in raw:
            raw = raw.replace("<math ", '<math display="block" ', 1)
        return raw
    except Exception:
        return None


def render_mermaid_png(
    code: str,
    mode: str,
    offline: bool,
    warnings: List[str],
    profile: Optional[ScreenProfile] = None,
) -> Optional[bytes]:
    """Render Mermaid diagram code to an opaque-white PNG sized for Kindle displays."""
    if mode == "none":
        return None

    active_profile = profile or SCREEN_PROFILES[DEFAULT_SCREEN_SIZE]
    css_width = max(480, active_profile.max_image_width // 2)

    # 1. Local CLI: mmdc or merman-cli
    if mode in ("auto", "local"):
        mmdc = shutil.which("mmdc")
        if mmdc:
            with tempfile.TemporaryDirectory() as td:
                src = Path(td) / "diag.mmd"
                dst = Path(td) / "diag.png"
                src.write_text(code, encoding="utf-8")
                proc = subprocess.run(
                    [
                        mmdc,
                        "-i",
                        str(src),
                        "-o",
                        str(dst),
                        "-b",
                        "white",
                        "-w",
                        str(css_width),
                        "-s",
                        "2",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode == 0 and dst.exists():
                    return optimize_image_for_kindle(
                        dst.read_bytes(),
                        "png",
                        active_profile.max_image_width,
                        active_profile.max_image_height,
                    )

        merman = shutil.which("merman-cli")
        if merman:
            with tempfile.TemporaryDirectory() as td:
                src = Path(td) / "diag.mmd"
                dst = Path(td) / "diag.png"
                src.write_text(code, encoding="utf-8")
                proc = subprocess.run(
                    [merman, "-i", str(src), "-o", str(dst)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode == 0 and dst.exists():
                    return optimize_image_for_kindle(
                        dst.read_bytes(),
                        "png",
                        active_profile.max_image_width,
                        active_profile.max_image_height,
                    )

        if mode == "local":
            warnings.append("Mermaid local renderer (mmdc/merman-cli) not found; using code fallback.")
            return None

    if offline:
        warnings.append("Offline mode enabled; Mermaid diagram rendered as formatted code block.")
        return None

    # 2. Remote Kroki POST API (no URL length limit, raw POST body)
    if mode in ("auto", "kroki"):
        try:
            req = urllib.request.Request(
                "https://kroki.io/mermaid/png",
                data=code.encode("utf-8"),
                headers={
                    "Content-Type": "text/plain; charset=utf-8",
                    "User-Agent": "md2kindle/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                if resp.status == 200:
                    data = resp.read()
                    if data.startswith(b"\x89PNG"):
                        return optimize_image_for_kindle(
                            data,
                            "png",
                            active_profile.max_image_width,
                            active_profile.max_image_height,
                        )
        except Exception as exc:
            warnings.append(f"Kroki Mermaid render failed ({exc}); trying fallback.")
            if mode == "kroki":
                return None

    # 3. Remote mermaid.ink pako GET API
    if mode in ("auto", "ink"):
        try:
            payload = ('{"code":' + json_escape(code) + ',"mermaid":{"theme":"neutral"}}').encode("utf-8")
            compressed = zlib.compress(payload, level=9)
            encoded = base64.urlsafe_b64encode(compressed).decode("ascii")
            url = (
                f"https://mermaid.ink/img/pako:{encoded}"
                f"?type=png&bgColor=ffffff&width={css_width}&scale=2"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "md2kindle/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                if resp.status == 200:
                    data = resp.read()
                    if data.startswith(b"\x89PNG"):
                        return optimize_image_for_kindle(
                            data,
                            "png",
                            active_profile.max_image_width,
                            active_profile.max_image_height,
                        )
        except Exception as exc:
            warnings.append(f"mermaid.ink render failed ({exc}); using code fallback.")

    return None


def json_escape(s: str) -> str:
    import json

    return json.dumps(s)


# ---------------------------------------------------------------------------
# Pure-Python Markdown -> Kindle-Safe XHTML Converter
# ---------------------------------------------------------------------------
class MarkdownToKindleXHTML:
    def __init__(
        self,
        base_dir: Path,
        table_mode: str = "auto",
        mermaid_mode: str = "auto",
        offline: bool = False,
        code_wrap: Union[int, str] = 0,
        screen_size: str = DEFAULT_SCREEN_SIZE,
    ) -> None:
        self.base_dir = base_dir
        self.profile = resolve_screen_profile(screen_size)
        self.table_mode = table_mode
        self.mermaid_mode = mermaid_mode
        self.offline = offline
        self.code_wrap = resolve_code_wrap(code_wrap, self.profile)
        self.assets: Dict[str, Asset] = {}
        self.warnings: List[str] = []
        self._img_counter = 0
        self._fn_defs: Dict[str, str] = {}
        self._chapter_fn_order: List[str] = []
        self._chapter_idx = 0

    def register_image_bytes(self, data: bytes, ext: str, media_type: str) -> str:
        digest = hashlib.sha256(data).hexdigest()[:12]
        key = f"{digest}.{ext}"
        if key in self.assets:
            return self.assets[key].href
        self._img_counter += 1
        href = f"images/img_{self._img_counter:03d}_{digest}.{ext}"
        item_id = f"img-{self._img_counter:03d}"
        self.assets[key] = Asset(href=href, media_type=media_type, data=data, item_id=item_id)
        return href

    def register_local_image(self, src: str) -> Optional[str]:
        if re.match(r"^https?://", src, re.I):
            return None
        clean_src = src.split("#", 1)[0].split("?", 1)[0]
        if clean_src.startswith("file://"):
            path = Path(clean_src[7:])
        else:
            path = (self.base_dir / clean_src).resolve()
        if not path.exists() or not path.is_file():
            self.warnings.append(f"Local image not found: {src}")
            return None
        ext = path.suffix.lstrip(".").lower() or "png"
        mtype = mimetypes.guess_type(path.name)[0] or f"image/{ext}"
        if ext == "svg":
            self.warnings.append(
                f"Image '{path.name}' is SVG; Amazon Send-to-Kindle recommends PNG/JPEG for diagrams."
            )
        data = path.read_bytes()
        data = optimize_image_for_kindle(
            data, ext, self.profile.max_image_width, self.profile.max_image_height
        )
        return self.register_image_bytes(data, ext, mtype)

    def _collect_footnotes(self, md_text: str) -> str:
        """Extract [^id]: footnote definitions before block parsing."""
        lines = md_text.splitlines()
        out: List[str] = []
        i = 0
        fn_re = re.compile(r"^\[\^([^\]]+)\]:\s*(.*)$")
        while i < len(lines):
            m = fn_re.match(lines[i])
            if m:
                fid = m.group(1).strip()
                parts = [m.group(2).strip()]
                i += 1
                while i < len(lines) and (lines[i].startswith("    ") or lines[i].startswith("\t")):
                    parts.append(lines[i].strip())
                    i += 1
                self._fn_defs[fid] = " ".join(p for p in parts if p)
            else:
                out.append(lines[i])
                i += 1
        return "\n".join(out)

    def parse_inline(self, text: str) -> str:
        """Convert inline Markdown constructs into strict XML-escaped XHTML."""
        placeholders: Dict[str, str] = {}

        def stash(fragment: str) -> str:
            token = f"\x00PH{len(placeholders)}\x00"
            placeholders[token] = fragment
            return token

        # 1. Inline code spans (`...`)
        def repl_code(m: re.Match) -> str:
            return stash(f"<code>{xml_escape(m.group(1))}</code>")

        text = re.sub(r"`([^`]+)`", repl_code, text)

        # 2. Inline math ($...$)
        def repl_math(m: re.Match) -> str:
            expr = m.group(1).strip()
            mathml = latex_to_kindle_mathml(expr, display=False)
            if mathml:
                return stash(mathml)
            return stash(f"<code>{xml_escape(expr)}</code>")

        text = re.sub(r"(?<!\$)\$(?!\$)([^$\n]+?)(?<!\$)\$(?!\$)", repl_math, text)

        # 3. Images ![alt](src)
        def repl_img(m: re.Match) -> str:
            alt = m.group(1)
            src = m.group(2).strip().split()[0]
            local_href = self.register_local_image(src)
            if local_href:
                return stash(f'<img src="{xml_escape(local_href)}" alt="{xml_escape(alt)}"/>')
            return stash(f'<em>[Image: {xml_escape(alt or src)}]</em>')

        text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, text)

        # 4. Links [label](url)
        def repl_link(m: re.Match) -> str:
            label = m.group(1)
            url = m.group(2).strip().split()[0]
            if url.startswith(("http://", "https://", "mailto:", "#")):
                inner = self.parse_inline(label)
                return stash(f'<a href="{xml_escape(url)}">{inner}</a>')
            return stash(xml_escape(label))

        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)

        # 5. Footnote references [^id]
        def repl_fn(m: re.Match) -> str:
            fid = m.group(1).strip()
            if fid not in self._fn_defs:
                return xml_escape(m.group(0))
            if fid not in self._chapter_fn_order:
                self._chapter_fn_order.append(fid)
            num = self._chapter_fn_order.index(fid) + 1
            safe_id = slugify(fid)
            ref_id = f"ref-c{self._chapter_idx}-{safe_id}"
            fn_id = f"fn-c{self._chapter_idx}-{safe_id}"
            return stash(
                f'<sup><a id="{ref_id}" href="#{fn_id}" epub:type="noteref">{num}</a></sup>'
            )

        text = re.sub(r"\[\^([^\]]+)\]", repl_fn, text)

        # Escape all remaining raw XML characters
        text = xml_escape(text)

        # 6. Bold + italic, bold, italic, strikethrough
        text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
        text = re.sub(r"~~(.+?)~~", r"<del>\1</del>", text)
        text = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", text)
        text = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"<em>\1</em>", text)

        # Restore stashed XHTML fragments (reverse order resolves nested placeholders like code inside links)
        for token, frag in reversed(list(placeholders.items())):
            text = text.replace(token, frag)
        return text

    def _wrap_code(self, code: str) -> str:
        if self.code_wrap <= 0:
            return code
        wrapped: List[str] = []
        for line in code.splitlines():
            while len(line) > self.code_wrap:
                wrapped.append(line[: self.code_wrap])
                line = line[self.code_wrap :]
            wrapped.append(line)
        return "\n".join(wrapped)

    def _render_table(self, header: List[str], rows: List[List[str]]) -> str:
        col_count = len(header)
        avg_row_chars = (
            sum(sum(len(c) for c in r) for r in rows) / max(len(rows), 1)
        )
        use_cards = self.table_mode == "cards" or (
            self.table_mode == "auto"
            and (
                col_count > self.profile.table_max_cols
                or avg_row_chars > self.profile.table_max_row_chars
            )
        )
        if use_cards:
            cards: List[str] = []
            for row in rows:
                padded = row + [""] * max(0, col_count - len(row))
                title_html = self.parse_inline(padded[0])
                items: List[str] = []
                for col_i in range(1, col_count):
                    val = padded[col_i].strip()
                    if not val or val in ("—", "-"):
                        continue
                    key_html = self.parse_inline(header[col_i])
                    val_html = self.parse_inline(val)
                    items.append(
                        f'  <p class="kv-row"><span class="kv-key">{key_html}:</span> {val_html}</p>'
                    )
                inner = "\n".join(items)
                cards.append(
                    f'<div class="kv-card">\n  <div class="kv-title">{title_html}</div>\n{inner}\n</div>'
                )
            return "\n".join(cards)

        # Native compact HTML table
        ths = "".join(f"<th>{self.parse_inline(h)}</th>" for h in header)
        body_rows: List[str] = []
        for row in rows:
            padded = row + [""] * max(0, col_count - len(row))
            tds = "".join(f"<td>{self.parse_inline(c)}</td>" for c in padded[:col_count])
            body_rows.append(f"    <tr>{tds}</tr>")
        return (
            "<table>\n"
            f"  <thead><tr>{ths}</tr></thead>\n"
            "  <tbody>\n"
            + "\n".join(body_rows)
            + "\n  </tbody>\n"
            "</table>"
        )

    @staticmethod
    def _split_table_row(line: str) -> List[str]:
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|"):
            s = s[:-1]
        return [cell.strip() for cell in re.split(r"(?<!\\)\|", s)]

    @staticmethod
    def _is_table_sep(line: str) -> bool:
        s = line.strip()
        if "|" not in s:
            return False
        cells = MarkdownToKindleXHTML._split_table_row(s)
        return bool(cells) and all(re.match(r"^:?-{2,}:?$", c) for c in cells)

    def convert_blocks(self, md_text: str, chapter_idx: int) -> Tuple[str, List[Tuple[str, str, str]]]:
        """Convert Markdown block content into Kindle-safe XHTML + chapter footnotes."""
        self._chapter_idx = chapter_idx
        self._chapter_fn_order = []

        lines = md_text.splitlines()
        n = len(lines)
        i = 0
        out: List[str] = []

        while i < n:
            line = lines[i]
            stripped = line.strip()

            if not stripped:
                i += 1
                continue

            # 1. Fenced code block (``` or ````)
            fence_m = re.match(r"^(`{3,}|~{3,})\s*([^\s`]*).*$", stripped)
            if fence_m:
                fence_char = fence_m.group(1)[0]
                fence_len = len(fence_m.group(1))
                lang = fence_m.group(2).lower()
                code_lines: List[str] = []
                i += 1
                while i < n:
                    end_m = re.match(rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$", lines[i].strip())
                    if end_m:
                        i += 1
                        break
                    code_lines.append(lines[i])
                    i += 1
                code_str = "\n".join(code_lines)

                if lang == "mermaid":
                    png = render_mermaid_png(
                        code_str,
                        self.mermaid_mode,
                        self.offline,
                        self.warnings,
                        profile=self.profile,
                    )
                    if png:
                        href = self.register_image_bytes(png, "png", "image/png")
                        out.append(
                            f'<figure>\n  <img src="{xml_escape(href)}" alt="Mermaid Diagram"/>\n'
                            f"  <figcaption>Diagram (tap image on Kindle to zoom)</figcaption>\n</figure>"
                        )
                    else:
                        out.append(
                            f'<pre class="mermaid-fallback"><code>{xml_escape(self._wrap_code(code_str))}</code></pre>\n'
                            f'<p class="mermaid-note">[Mermaid diagram rendered as source text]</p>'
                        )
                else:
                    out.append(f"<pre><code>{xml_escape(self._wrap_code(code_str))}</code></pre>")
                continue

            # 2. Display Math block ($$ ... $$)
            if stripped.startswith("$$"):
                math_lines: List[str] = []
                if stripped.endswith("$$") and len(stripped) > 4:
                    expr = stripped[2:-2].strip()
                    i += 1
                else:
                    rest = stripped[2:].strip()
                    if rest:
                        math_lines.append(rest)
                    i += 1
                    while i < n and not lines[i].strip().endswith("$$"):
                        math_lines.append(lines[i])
                        i += 1
                    if i < n:
                        tail = lines[i].strip()[:-2].strip()
                        if tail:
                            math_lines.append(tail)
                        i += 1
                    expr = "\n".join(math_lines).strip()
                mathml = latex_to_kindle_mathml(expr, display=True)
                if mathml:
                    out.append(f'<div class="math-block">{mathml}</div>')
                else:
                    out.append(f"<pre><code>{xml_escape(expr)}</code></pre>")
                continue

            # 3. Horizontal rule
            if re.match(r"^(\*{3,}|-{3,}|_{3,})$", stripped):
                out.append("<hr/>")
                i += 1
                continue

            # 4. ATX Heading (# to ######)
            h_m = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", stripped)
            if h_m:
                level = len(h_m.group(1))
                text = h_m.group(2).strip()
                hid = slugify(text)
                out.append(f'<h{level} id="{hid}">{self.parse_inline(text)}</h{level}>')
                i += 1
                continue

            # 5. Blockquote or GitHub Alert (> [!NOTE] ...)
            if stripped.startswith(">"):
                q_lines: List[str] = []
                while i < n and lines[i].strip().startswith(">"):
                    q_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                    i += 1
                alert_m = re.match(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(.*)$", q_lines[0], re.I)
                if alert_m:
                    kind = alert_m.group(1).upper()
                    first_rest = alert_m.group(2).strip()
                    body_lines = ([first_rest] if first_rest else []) + q_lines[1:]
                    body_paras = "\n".join(
                        f"  <p>{self.parse_inline(p.strip())}</p>"
                        for p in "\n".join(body_lines).split("\n\n")
                        if p.strip()
                    )
                    out.append(
                        f'<div class="callout">\n'
                        f'  <div class="callout-title">{kind}</div>\n'
                        f"{body_paras}\n"
                        f"</div>"
                    )
                else:
                    body_paras = "\n".join(
                        f"  <p>{self.parse_inline(p.strip())}</p>"
                        for p in "\n".join(q_lines).split("\n\n")
                        if p.strip()
                    )
                    out.append(f"<blockquote>\n{body_paras}\n</blockquote>")
                continue

            # 6. GFM Table
            if "|" in stripped and i + 1 < n and self._is_table_sep(lines[i + 1]):
                header = self._split_table_row(lines[i])
                i += 2
                rows: List[List[str]] = []
                while i < n and lines[i].strip() and "|" in lines[i]:
                    rows.append(self._split_table_row(lines[i]))
                    i += 1
                out.append(self._render_table(header, rows))
                continue

            # 7. Unordered / Ordered Lists (with basic nesting)
            ul_m = re.match(r"^(\s*)([-*+])\s+(.*)$", line)
            ol_m = re.match(r"^(\s*)(\d+)\.\s+(.*)$", line)
            if ul_m or ol_m:
                list_html, i = self._parse_list(lines, i)
                out.append(list_html)
                continue

            # 8. Standalone image paragraph -> semantic <figure>
            img_only = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
            if img_only:
                alt = img_only.group(1)
                src = img_only.group(2).strip().split()[0]
                local_href = self.register_local_image(src)
                if local_href:
                    cap = f"\n  <figcaption>{xml_escape(alt)}</figcaption>" if alt else ""
                    out.append(
                        f'<figure>\n  <img src="{xml_escape(local_href)}" alt="{xml_escape(alt)}"/>{cap}\n</figure>'
                    )
                else:
                    out.append(f"<p><em>[Image: {xml_escape(alt or src)}]</em></p>")
                i += 1
                continue

            # 9. Paragraph
            p_lines = [stripped]
            i += 1
            while i < n:
                nxt = lines[i].strip()
                if (
                    not nxt
                    or nxt.startswith(("#", ">", "```", "~~~", "$$"))
                    or re.match(r"^(\*{3,}|-{3,}|_{3,})$", nxt)
                    or re.match(r"^(\s*)([-*+]|\d+\.)\s+", lines[i])
                    or ("|" in nxt and i + 1 < n and self._is_table_sep(lines[i + 1]))
                ):
                    break
                p_lines.append(nxt)
                i += 1
            out.append(f"<p>{self.parse_inline(' '.join(p_lines))}</p>")

        # Collect chapter-local Kindle pop-up footnotes
        chapter_footnotes: List[Tuple[str, str, str]] = []
        if self._chapter_fn_order:
            fn_blocks: List[str] = ['<section class="footnotes">']
            for idx, fid in enumerate(self._chapter_fn_order, start=1):
                safe_id = slugify(fid)
                ref_id = f"ref-c{self._chapter_idx}-{safe_id}"
                fn_id = f"fn-c{self._chapter_idx}-{safe_id}"
                fn_html = self.parse_inline(self._fn_defs[fid])
                fn_blocks.append(
                    f'  <aside id="{fn_id}" epub:type="footnote">'
                    f'<p><a href="#{ref_id}">{idx}.</a> {fn_html}</p></aside>'
                )
                chapter_footnotes.append((fn_id, ref_id, fn_html))
            fn_blocks.append("</section>")
            out.append("\n".join(fn_blocks))

        return "\n\n".join(out), chapter_footnotes

    def _parse_list(self, lines: List[str], start: int) -> Tuple[str, int]:
        n = len(lines)
        i = start
        first_ol = re.match(r"^(\s*)\d+\.\s+", lines[i])
        base_indent = len(re.match(r"^(\s*)", lines[i]).group(1))
        tag = "ol" if first_ol else "ul"
        items: List[str] = []

        while i < n:
            line = lines[i]
            if not line.strip():
                break
            indent = len(re.match(r"^(\s*)", line).group(1))
            if indent < base_indent:
                break
            if indent > base_indent:
                sub_html, i = self._parse_list(lines, i)
                if items:
                    items[-1] = items[-1][:-5] + "\n" + sub_html + "\n</li>"
                continue
            m_ul = re.match(r"^\s*[-*+]\s+(.*)$", line)
            m_ol = re.match(r"^\s*\d+\.\s+(.*)$", line)
            if tag == "ul" and m_ul:
                text = m_ul.group(1).strip()
            elif tag == "ol" and m_ol:
                text = m_ol.group(1).strip()
            else:
                break
            # GFM task list checkboxes
            if text.startswith("[x] ") or text.startswith("[X] "):
                items.append(f"<li>&#9745; {self.parse_inline(text[4:])}</li>")
            elif text.startswith("[ ] "):
                items.append(f"<li>&#9744; {self.parse_inline(text[4:])}</li>")
            else:
                items.append(f"<li>{self.parse_inline(text)}</li>")
            i += 1
        return f"<{tag}>\n" + "\n".join(items) + f"\n</{tag}>", i


# ---------------------------------------------------------------------------
# Chapter Splitting & EPUB 3 Packaging
# ---------------------------------------------------------------------------
def split_markdown_chapters(
    md_text: str, split_level: int, default_title: str
) -> List[Tuple[str, str]]:
    """Split a single Markdown document into (title, markdown_body) chapters."""
    if split_level <= 0:
        return [(default_title, md_text)]

    lines = md_text.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0
    sections: List[Tuple[str, List[str]]] = []
    cur_title = ""
    cur_lines: List[str] = []

    for line in lines:
        s = line.strip()
        fm = re.match(r"^(`{3,}|~{3,})", s)
        if fm:
            if not in_fence:
                in_fence = True
                fence_char = fm.group(1)[0]
                fence_len = len(fm.group(1))
            elif s.startswith(fence_char * fence_len) and s.strip(fence_char) == "":
                in_fence = False
            cur_lines.append(line)
            continue

        if not in_fence:
            hm = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", s)
            if hm and len(hm.group(1)) <= split_level:
                # Start a new chapter if we already accumulated meaningful content
                if cur_lines and any(l.strip() for l in cur_lines):
                    sections.append((cur_title or default_title, cur_lines))
                    cur_lines = [line]
                    cur_title = hm.group(2).strip()
                    continue
                if not cur_title:
                    cur_title = hm.group(2).strip()
        cur_lines.append(line)

    if cur_lines and any(l.strip() for l in cur_lines):
        sections.append((cur_title or default_title, cur_lines))

    return [(t, "\n".join(ls)) for t, ls in sections] or [(default_title, md_text)]


def xhtml_wrapper(title: str, body: str, lang: str = "en") -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!DOCTYPE html>\n"
        f'<html xmlns="http://www.w3.org/1999/xhtml" '
        f'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{xml_escape(lang)}" lang="{xml_escape(lang)}">\n'
        "<head>\n"
        '  <meta charset="UTF-8"/>\n'
        f"  <title>{xml_escape(title)}</title>\n"
        '  <link rel="stylesheet" type="text/css" href="styles.css"/>\n'
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def build_epub(
    inputs: List[Path],
    output: Path,
    title_override: Optional[str] = None,
    author_override: Optional[str] = None,
    lang_override: Optional[str] = None,
    cover_path: Optional[Path] = None,
    split_level: int = 2,
    table_mode: str = "auto",
    mermaid_mode: str = "auto",
    offline: bool = False,
    code_wrap: Union[int, str] = 0,
    screen_size: str = DEFAULT_SCREEN_SIZE,
) -> Tuple[Path, List[str]]:
    profile = resolve_screen_profile(screen_size)
    resolved_wrap = resolve_code_wrap(code_wrap, profile)
    meta = BookMeta()
    all_raw_chapters: List[Tuple[str, str, Path]] = []

    for md_path in inputs:
        raw = md_path.read_text(encoding="utf-8")
        fm, body = parse_frontmatter(raw)
        if not meta.title or meta.title == "Untitled Document":
            if "title" in fm:
                meta.title = fm["title"]
            else:
                # Try first H1
                h1 = re.search(r"^#\s+(.+?)\s*#*$", body, re.M)
                meta.title = h1.group(1).strip() if h1 else md_path.stem.replace("-", " ").replace("_", " ").title()
        if "author" in fm and meta.author == "Markdown to Kindle":
            meta.author = fm["author"]
        if "subtitle" in fm and not meta.subtitle:
            meta.subtitle = fm["subtitle"]
        if "language" in fm:
            meta.language = fm["language"]
        if "description" in fm and not meta.description:
            meta.description = fm["description"]

        if len(inputs) == 1:
            for c_title, c_md in split_markdown_chapters(body, split_level, meta.title):
                all_raw_chapters.append((c_title, c_md, md_path.parent))
        else:
            file_title = fm.get("title") or md_path.stem.replace("-", " ").replace("_", " ").title()
            all_raw_chapters.append((file_title, body, md_path.parent))

    if title_override:
        meta.title = title_override
    if author_override:
        meta.author = author_override
    if lang_override:
        meta.language = lang_override

    chapters: List[Chapter] = []
    shared_assets: Dict[str, Asset] = {}
    warnings: List[str] = []

    # Pre-scan footnotes across all chapters of single-file inputs so cross-section footnotes resolve
    global_fn_defs: Dict[str, str] = {}
    cleaned_chapters: List[Tuple[str, str, Path]] = []
    for c_title, c_md, c_dir in all_raw_chapters:
        tmp_conv = MarkdownToKindleXHTML(c_dir, screen_size=profile.name)
        stripped_md = tmp_conv._collect_footnotes(c_md)
        global_fn_defs.update(tmp_conv._fn_defs)
        cleaned_chapters.append((c_title, stripped_md, c_dir))

    for idx, (c_title, c_md, c_dir) in enumerate(cleaned_chapters, start=1):
        conv = MarkdownToKindleXHTML(
            base_dir=c_dir,
            table_mode=table_mode,
            mermaid_mode=mermaid_mode,
            offline=offline,
            code_wrap=resolved_wrap,
            screen_size=profile.name,
        )
        conv.assets = shared_assets
        conv._img_counter = len(shared_assets)
        conv._fn_defs = dict(global_fn_defs)
        body_html, fns = conv.convert_blocks(c_md, chapter_idx=idx)
        warnings.extend(conv.warnings)
        chapters.append(Chapter(cid=f"ch{idx:02d}", title=c_title, body_html=body_html, footnotes=fns))

    # Optional cover image (preserve high-res cover up to 1600x2560 across all Kindles)
    cover_asset: Optional[Asset] = None
    if cover_path:
        if not cover_path.exists():
            raise FileNotFoundError(f"Cover image not found: {cover_path}")
        c_ext = cover_path.suffix.lstrip(".").lower() or "jpg"
        c_mtype = mimetypes.guess_type(cover_path.name)[0] or "image/jpeg"
        c_bytes = cover_path.read_bytes()
        c_bytes = optimize_image_for_kindle(
            c_bytes,
            c_ext,
            max(profile.max_image_width, 1600),
            max(profile.max_image_height, 2560),
        )
        cover_asset = Asset(
            href=f"images/cover.{c_ext}",
            media_type=c_mtype,
            data=c_bytes,
            item_id="cover-image",
        )

    book_uuid = f"urn:uuid:{uuid.uuid4()}"
    modified = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Title page XHTML (when no separate cover image, gives Kindle a clean opening page)
    title_body = [f'<div class="title-page">\n  <h1>{xml_escape(meta.title)}</h1>']
    if meta.subtitle:
        title_body.append(f'  <p class="title-subtitle">{xml_escape(meta.subtitle)}</p>')
    title_body.append(f'  <p class="title-meta">{xml_escape(meta.author)}</p>\n</div>')
    title_xhtml = xhtml_wrapper(meta.title, "\n".join(title_body), meta.language)

    # EPUB 3 Navigation Document (nav.xhtml)
    nav_lis = "\n".join(
        f'      <li><a href="{c.cid}.xhtml">{xml_escape(c.title)}</a></li>' for c in chapters
    )
    nav_xhtml = xhtml_wrapper(
        "Table of Contents",
        f'<h1>Table of Contents</h1>\n<nav epub:type="toc" id="toc">\n  <ol>\n{nav_lis}\n  </ol>\n</nav>',
        meta.language,
    )

    # EPUB 2 NCX (toc.ncx) for rock-solid Kindle Go-To navigation
    ncx_points = "\n".join(
        f'    <navPoint id="navPoint-{i}" playOrder="{i}">\n'
        f"      <navLabel><text>{xml_escape(c.title)}</text></navLabel>\n"
        f'      <content src="{c.cid}.xhtml"/>\n'
        "    </navPoint>"
        for i, c in enumerate(chapters, start=1)
    )
    toc_ncx = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        "  <head>\n"
        f'    <meta name="dtb:uid" content="{book_uuid}"/>\n'
        '    <meta name="dtb:depth" content="1"/>\n'
        '    <meta name="dtb:totalPageCount" content="0"/>\n'
        '    <meta name="dtb:maxPageNumber" content="0"/>\n'
        "  </head>\n"
        f"  <docTitle><text>{xml_escape(meta.title)}</text></docTitle>\n"
        f"  <navMap>\n{ncx_points}\n  </navMap>\n"
        "</ncx>\n"
    )

    # OPF Manifest & Spine
    manifest_items = [
        '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '    <item id="css" href="styles.css" media-type="text/css"/>',
        '    <item id="titlepage" href="title.xhtml" media-type="application/xhtml+xml"/>',
    ]
    cover_meta = ""
    if cover_asset:
        manifest_items.append(
            f'    <item id="{cover_asset.item_id}" href="{cover_asset.href}" '
            f'media-type="{cover_asset.media_type}" properties="cover-image"/>'
        )
        cover_meta = f'    <meta name="cover" content="{cover_asset.item_id}"/>\n'

    for asset in shared_assets.values():
        manifest_items.append(
            f'    <item id="{asset.item_id}" href="{asset.href}" media-type="{asset.media_type}"/>'
        )
    for c in chapters:
        manifest_items.append(
            f'    <item id="{c.cid}" href="{c.cid}.xhtml" media-type="application/xhtml+xml"/>'
        )

    spine_items = ['    <itemref idref="titlepage"/>', '    <itemref idref="nav"/>'] + [
        f'    <itemref idref="{c.cid}"/>' for c in chapters
    ]

    desc_xml = f"    <dc:description>{xml_escape(meta.description)}</dc:description>\n" if meta.description else ""
    content_opf = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="pub-id">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'    <dc:identifier id="pub-id">{book_uuid}</dc:identifier>\n'
        f"    <dc:title>{xml_escape(meta.title)}</dc:title>\n"
        f"    <dc:creator>{xml_escape(meta.author)}</dc:creator>\n"
        f"    <dc:language>{xml_escape(meta.language)}</dc:language>\n"
        f"{desc_xml}"
        f'    <meta property="dcterms:modified">{modified}</meta>\n'
        f"{cover_meta}"
        "  </metadata>\n"
        "  <manifest>\n"
        + "\n".join(manifest_items)
        + "\n  </manifest>\n"
        '  <spine toc="ncx">\n'
        + "\n".join(spine_items)
        + "\n  </spine>\n"
        "  <guide>\n"
        '    <reference type="toc" title="Table of Contents" href="nav.xhtml"/>\n'
        f'    <reference type="text" title="Start" href="{chapters[0].cid}.xhtml"/>\n'
        "  </guide>\n"
        "</package>\n"
    )

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        "  <rootfiles>\n"
        '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
        "  </rootfiles>\n"
        "</container>\n"
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w") as zf:
        # Strict OCF / Send-to-Kindle rule: mimetype MUST be first, uncompressed, empty extra
        zi = zipfile.ZipInfo("mimetype")
        zi.compress_type = zipfile.ZIP_STORED
        zi.extra = b""
        zf.writestr(zi, b"application/epub+zip")

        zf.writestr("META-INF/container.xml", container_xml.encode("utf-8"), zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/content.opf", content_opf.encode("utf-8"), zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/toc.ncx", toc_ncx.encode("utf-8"), zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/styles.css", KINDLE_CSS.encode("utf-8"), zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/title.xhtml", title_xhtml.encode("utf-8"), zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/nav.xhtml", nav_xhtml.encode("utf-8"), zipfile.ZIP_DEFLATED)

        for c in chapters:
            zf.writestr(
                f"OEBPS/{c.cid}.xhtml",
                xhtml_wrapper(c.title, c.body_html, meta.language).encode("utf-8"),
                zipfile.ZIP_DEFLATED,
            )

        if cover_asset:
            zf.writestr(f"OEBPS/{cover_asset.href}", cover_asset.data, zipfile.ZIP_DEFLATED)

        for asset in shared_assets.values():
            zf.writestr(f"OEBPS/{asset.href}", asset.data, zipfile.ZIP_DEFLATED)

    return output, warnings


# ---------------------------------------------------------------------------
# Built-in EPUB 3 + Send-to-Kindle Validator
# ---------------------------------------------------------------------------
def validate_epub(epub_path: Path) -> Tuple[List[str], List[str]]:
    """Validate EPUB 3 structure and Amazon Send-to-Kindle KFX hazards."""
    errors: List[str] = []
    warnings: List[str] = []

    if not epub_path.exists():
        return [f"File does not exist: {epub_path}"], warnings

    with zipfile.ZipFile(epub_path, "r") as zf:
        infos = zf.infolist()
        if not infos:
            return ["EPUB archive is empty."], warnings

        first = infos[0]
        if first.filename != "mimetype":
            errors.append(f"First ZIP entry must be 'mimetype', found '{first.filename}'.")
        if first.compress_type != zipfile.ZIP_STORED:
            errors.append("'mimetype' entry must be uncompressed (ZIP_STORED).")
        if first.extra:
            errors.append("'mimetype' ZIP extra field must be empty.")
        if zf.read("mimetype") != b"application/epub+zip":
            errors.append("'mimetype' content must be exact ASCII 'application/epub+zip'.")

        names = set(zf.namelist())
        for required in ("META-INF/container.xml", "OEBPS/content.opf", "OEBPS/nav.xhtml", "OEBPS/toc.ncx"):
            if required not in names:
                errors.append(f"Missing required EPUB/Kindle file: {required}")

        for info in infos:
            if info.filename.endswith((".xml", ".opf", ".ncx", ".xhtml")):
                raw = zf.read(info.filename)
                if raw.startswith(b"\xef\xbb\xbf"):
                    errors.append(f"UTF-8 BOM detected in {info.filename} (Send-to-Kindle rejects BOM).")
                try:
                    ET.fromstring(raw)
                except ET.ParseError as exc:
                    errors.append(f"Malformed XML in {info.filename}: {exc}")
                text = raw.decode("utf-8", errors="replace")
                if "<menclose" in text:
                    errors.append(f"Kindle E016 hazard: <menclose> found in {info.filename}.")
                if "<script" in text:
                    warnings.append(f"<script> tag found in {info.filename} (stripped by Kindle).")
                if "&nbsp;" in text:
                    errors.append(f"Named entity &nbsp; found in {info.filename} (use &#160;).")

        if "OEBPS/content.opf" in names:
            opf_text = zf.read("OEBPS/content.opf").decode("utf-8", errors="replace")
            if "dcterms:modified" not in opf_text:
                errors.append("Missing required EPUB 3 metadata 'dcterms:modified' in content.opf.")

    return errors, warnings


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def resolve_inputs(raw_inputs: List[str]) -> List[Path]:
    paths: List[Path] = []
    for item in raw_inputs:
        p = Path(item).expanduser().resolve()
        if p.is_dir():
            md_files = sorted(p.glob("*.md"))
            if not md_files:
                raise FileNotFoundError(f"No .md files found in directory: {p}")
            paths.extend(md_files)
        elif p.is_file():
            paths.append(p)
        else:
            raise FileNotFoundError(f"Input path not found: {item}")
    return paths


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="md_to_epub.py",
        description="Convert Markdown file(s) into a Kindle-optimized EPUB 3 e-book.",
    )
    parser.add_argument("inputs", nargs="+", help="Input Markdown file(s) or directory of .md files.")
    parser.add_argument("-o", "--output", help="Output .epub file path (default: <first-input>.epub).")
    parser.add_argument("--title", help="Override book title.")
    parser.add_argument("--author", help="Override book author.")
    parser.add_argument("--lang", default="en", help="BCP-47 book language (default: en).")
    parser.add_argument("--cover", help="Optional cover image path (PNG/JPEG).")
    parser.add_argument(
        "--split-level",
        type=int,
        default=2,
        choices=[0, 1, 2],
        help="Heading level to split chapters on for single-file input (0=none, 1=H1, 2=H1+H2; default: 2).",
    )
    parser.add_argument(
        "--screen-size",
        choices=list(SCREEN_PROFILES.keys()),
        default=DEFAULT_SCREEN_SIZE,
        help=(
            "Target Kindle screen size class for table reflow, diagram sizing, and image scaling "
            "(compact=6\", standard=7\" [default], large=10\"+)."
        ),
    )
    parser.add_argument(
        "--table-mode",
        choices=["auto", "cards", "table"],
        default="auto",
        help="How to render tables for Kindle screen width (default: auto — cards for wide tables).",
    )
    parser.add_argument(
        "--mermaid",
        choices=["auto", "local", "kroki", "ink", "none"],
        default="auto",
        help="Mermaid diagram rendering strategy (default: auto).",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Disable remote Mermaid rendering APIs (local CLI or code fallback only).",
    )
    parser.add_argument(
        "--code-wrap",
        default="0",
        help=(
            "Hard-wrap code block lines at N characters, 'auto' (match --screen-size), "
            "or 0 for soft CSS pre-wrap (default: 0)."
        ),
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        default=True,
        help="Run built-in EPUB 3 & Send-to-Kindle validation after generation (default: enabled).",
    )
    parser.add_argument(
        "--no-validate",
        dest="validate",
        action="store_false",
        help="Skip post-build validation.",
    )

    args = parser.parse_args(argv)
    try:
        input_paths = resolve_inputs(args.inputs)
        profile = resolve_screen_profile(args.screen_size)
        resolved_code_wrap = resolve_code_wrap(args.code_wrap, profile)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    out_path = (
        Path(args.output).expanduser().resolve()
        if args.output
        else input_paths[0].with_suffix(".epub")
    )
    cover_path = Path(args.cover).expanduser().resolve() if args.cover else None

    out_file, build_warnings = build_epub(
        inputs=input_paths,
        output=out_path,
        title_override=args.title,
        author_override=args.author,
        lang_override=args.lang,
        cover_path=cover_path,
        split_level=args.split_level,
        table_mode=args.table_mode,
        mermaid_mode=args.mermaid,
        offline=args.offline,
        code_wrap=resolved_code_wrap,
        screen_size=args.screen_size,
    )

    for w in build_warnings:
        print(f"Warning: {w}", file=sys.stderr)

    if args.validate:
        errors, val_warnings = validate_epub(out_file)
        for w in val_warnings:
            print(f"Validation warning: {w}", file=sys.stderr)
        if errors:
            for e in errors:
                print(f"Validation ERROR: {e}", file=sys.stderr)
            return 1

    size_kb = out_file.stat().st_size / 1024.0
    print(f"Created valid Kindle EPUB 3: {out_file} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

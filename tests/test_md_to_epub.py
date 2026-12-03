import importlib.util
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "skills" / "md-to-epub" / "scripts" / "md_to_epub.py"

spec = importlib.util.spec_from_file_location("md_to_epub", SCRIPT_PATH)
md_to_epub = importlib.util.module_from_spec(spec)
sys.modules["md_to_epub"] = md_to_epub
spec.loader.exec_module(md_to_epub)

SAMPLE_MD = """\
---
title: Kindle Test Book
author: Test Author
subtitle: E-Ink Verification
---

# Chapter One: Basics

> [!NOTE]
> This is a GitHub alert with **bold**, *italic*, ~~strike~~, and `inline_code`.

Regular paragraph with a footnote[^1] and a [link](https://example.com).

- [x] Completed task
- [ ] Open task
  - Nested item

## Chapter Two: Tables & Code

Compact 2-column table:

| Key | Value |
| --- | --- |
| Format | EPUB 3 |
| Target | Kindle |

Wide 4-column table (should become stacked cards in auto mode):

| Component | Keep | Strip | Stub |
| --- | --- | --- | --- |
| HALs | hwcomposer | Telephony | Audio |
| Apps | WebView | Dialer | — |

```mermaid
flowchart LR
  A[Markdown] --> B[EPUB 3]
```

```python
print("hello & <kindle>")
```

[^1]: Interactive Kindle pop-up footnote content.
"""


class TestMdToEpub(unittest.TestCase):
    def test_full_conversion_and_kindle_validation(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            md_file = tmp / "sample.md"
            epub_file = tmp / "sample.epub"
            md_file.write_text(SAMPLE_MD, encoding="utf-8")

            out, _ = md_to_epub.build_epub(
                inputs=[md_file],
                output=epub_file,
                split_level=2,
                table_mode="auto",
                mermaid_mode="none",
                offline=True,
            )
            self.assertTrue(out.exists())

            errors, _ = md_to_epub.validate_epub(out)
            self.assertEqual(errors, [], f"Validation failed: {errors}")

            with zipfile.ZipFile(out, "r") as zf:
                names = zf.namelist()
                self.assertEqual(names[0], "mimetype")
                self.assertIn("OEBPS/nav.xhtml", names)
                self.assertIn("OEBPS/toc.ncx", names)
                self.assertIn("OEBPS/ch01.xhtml", names)
                self.assertIn("OEBPS/ch02.xhtml", names)

                ch1 = zf.read("OEBPS/ch01.xhtml").decode("utf-8")
                self.assertIn('class="callout"', ch1)
                self.assertIn('epub:type="noteref"', ch1)
                self.assertIn('epub:type="footnote"', ch1)
                self.assertIn("&#9745;", ch1)

                ch2 = zf.read("OEBPS/ch02.xhtml").decode("utf-8")
                # Compact 2-col table stays <table>, wide 4-col becomes stacked .kv-card
                self.assertIn("<table>", ch2)
                self.assertIn('class="kv-card"', ch2)
                self.assertIn("hello &amp; &lt;kindle&gt;", ch2)
                self.assertIn("mermaid-fallback", ch2)

                css = zf.read("OEBPS/styles.css").decode("utf-8")
                # Ensure Kindle Dark Mode isn't broken by hardcoded body text/background colors
                self.assertNotIn("color: #000", css)
                self.assertNotIn("background-color: #fff", css)

    def test_screen_size_profiles_and_auto_code_wrap(self):
        std = md_to_epub.resolve_screen_profile("standard")
        self.assertEqual((std.max_image_width, std.max_image_height), (1264, 1680))
        self.assertEqual(md_to_epub.resolve_code_wrap("auto", std), 52)

        compact = md_to_epub.resolve_screen_profile("compact")
        large = md_to_epub.resolve_screen_profile("large")
        self.assertLess(compact.max_image_width, std.max_image_width)
        self.assertGreater(large.max_image_width, std.max_image_width)

        # Medium-density 3-column table (~92 chars/row): cards on compact, native table on standard/large
        md_content = (
            "# Tables & Code\n\n"
            "See [`docs/guide.md`](./docs/guide.md) for details.\n\n"
            "| Field | Description | Notes |\n"
            "| --- | --- | --- |\n"
            "| Endpoint | Primary synchronization handler service path | Retries with exponential backoff policy |\n\n"
            "```text\n"
            + ("x" * 70)
            + "\n```\n"
        )
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            md_file = tmp / "profiles.md"
            md_file.write_text(md_content, encoding="utf-8")

            compact_epub = tmp / "compact.epub"
            md_to_epub.build_epub(
                inputs=[md_file],
                output=compact_epub,
                mermaid_mode="none",
                offline=True,
                screen_size="compact",
                code_wrap="auto",
            )
            self.assertEqual(md_to_epub.validate_epub(compact_epub)[0], [])
            with zipfile.ZipFile(compact_epub, "r") as zf:
                ch1 = zf.read("OEBPS/ch01.xhtml").decode("utf-8")
                self.assertIn("<code>docs/guide.md</code>", ch1)
                self.assertIn('class="kv-card"', ch1)
                self.assertIn(("x" * 42) + "\n" + ("x" * 28), ch1)

            standard_epub = tmp / "standard.epub"
            rc = md_to_epub.main(
                [
                    str(md_file),
                    "-o",
                    str(standard_epub),
                    "--screen-size",
                    "standard",
                    "--code-wrap",
                    "auto",
                    "--mermaid",
                    "none",
                    "--offline",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertEqual(md_to_epub.validate_epub(standard_epub)[0], [])
            with zipfile.ZipFile(standard_epub, "r") as zf:
                ch1 = zf.read("OEBPS/ch01.xhtml").decode("utf-8")
                self.assertIn("<code>docs/guide.md</code>", ch1)
                self.assertIn("<table>", ch1)
                self.assertNotIn('class="kv-card"', ch1)
                self.assertIn(("x" * 52) + "\n" + ("x" * 18), ch1)

            # 4-column table stays native table on large screens
            wide_md = tmp / "wide.md"
            wide_md.write_text(
                "# Wide\n\n| A | B | C | D |\n| --- | --- | --- | --- |\n| 1 | 2 | 3 | 4 |\n",
                encoding="utf-8",
            )
            large_epub = tmp / "large.epub"
            md_to_epub.build_epub(
                inputs=[wide_md],
                output=large_epub,
                mermaid_mode="none",
                offline=True,
                screen_size="large",
            )
            with zipfile.ZipFile(large_epub, "r") as zf:
                ch1 = zf.read("OEBPS/ch01.xhtml").decode("utf-8")
                self.assertIn("<table>", ch1)
                self.assertNotIn('class="kv-card"', ch1)

    def test_local_image_embedding(self):
        # Minimal valid 1x1 PNG
        tiny_png = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
            b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "pic.png").write_bytes(tiny_png)
            md_file = tmp / "img.md"
            md_file.write_text("# Visual\n\n![Tiny diagram](pic.png)\n", encoding="utf-8")
            epub_file = tmp / "img.epub"

            out, _ = md_to_epub.build_epub(
                inputs=[md_file],
                output=epub_file,
                cover_path=tmp / "pic.png",
                mermaid_mode="none",
                offline=True,
            )
            errors, _ = md_to_epub.validate_epub(out)
            self.assertEqual(errors, [])
            with zipfile.ZipFile(out, "r") as zf:
                opf = zf.read("OEBPS/content.opf").decode("utf-8")
                self.assertIn('properties="cover-image"', opf)
                self.assertIn('name="cover"', opf)
                self.assertTrue(any(n.startswith("OEBPS/images/img_") for n in zf.namelist()))


if __name__ == "__main__":
    unittest.main()

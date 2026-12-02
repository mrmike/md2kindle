# Kindle Paperwhite & Send-to-Kindle EPUB 3 Reference

## Amazon Send-to-Kindle (KFX) Strict Rules

1. **OCF `mimetype`**: Must be the first file in the ZIP archive, stored uncompressed (`ZIP_STORED`), with empty extra header fields and exact content `application/epub+zip` (no trailing newline).
2. **Strict UTF-8 XML**: Every `.xhtml`, `.opf`, `.ncx`, and `.xml` file must be valid UTF-8 (no BOM), self-close void tags (`<br/>`, `<hr/>`, `<img .../>`), and avoid HTML named entities like `&nbsp;` (use `&#160;` or UTF-8 characters).
3. **Dual Navigation**: Include both EPUB 3 `nav.xhtml` (`properties="nav"`) and EPUB 2 `toc.ncx` (`<spine toc="ncx">`) so Kindle's *Go To -> Table of Contents* works reliably across all firmware versions.
4. **Dark-Mode–Safe CSS**: Never hardcode `color`, `background-color`, `font-family`, or fixed `line-height` on `body` or `p`. Kindle Dark Mode and user font controls depend on inheriting defaults.
5. **Raster Diagrams**: Amazon's KFX converter often drops or mangles inline `<svg>`. Always rasterize Mermaid or vector diagrams to opaque-white PNGs (transparent PNGs can render with black boxes on E-Ink).
6. **Narrow-Screen Tables**: Wide 4+ column tables collapse poorly on 6.8"–7" Paperwhite screens. Default `--table-mode auto` automatically reformats wide tables into stacked key-value cards while keeping compact 2–3 column tables as native HTML `<table>`.
7. **Kindle Pop-Up Footnotes**: Requires bi-directional links with `epub:type="noteref"` in body text and `<aside id="..." epub:type="footnote">` at the end of the chapter.
8. **MathML E016 Trap**: If converting LaTeX to MathML, always strip `<menclose>` tags (a single `<menclose>` triggers Amazon KFX Error E016 and locks the book into non-reflowable fixed-layout mode).

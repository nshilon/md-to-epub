# Markdown → EPUB

A complete guide to converting Markdown files to EPUB using Python and `uv`.

Convert one or more Markdown files (with code fences, tables, Mermaid diagrams,
and inline images) into a single, beautifully formatted EPUB.

---

## Quick Start

1. **Clone and install dependencies:**

   ```bash
   git clone https://github.com/nshilon/md-to-epub
   cd md-to-epub
   uv sync
   ```

2. **Install the global CLI:**

   ```bash
   uv tool install --python 3.12 .
   ```

3. **Convert Markdown to EPUB:**

   ```bash
   md2epub 00_README.md 01_PRD.md 02_SYSTEM-DESIGN.md -o my-book.epub -t "My Book"
   ```

---

## Setup with `uv`

Open your terminal, create the project, and add the dependencies.

```bash
git clone https://github.com/nshilon/md-to-epub

cd md-to-epub

uv sync
```

The `uv sync` command installs the Python runtime dependencies
(`markdown`, `ebooklib`, `beautifulsoup4`, `pygments`, `requests`).

To pick up code changes later and reinstall the global CLI:

```bash
uv tool install --python 3.12 --reinstall .
```

`--python 3.12` (or any version satisfying `requires-python >= 3.11`) is optional
if your default Python is fine; it is shown here so the version is explicit.

### Preparing a custom font (optional)

To embed **Google Sans Flex**:

1. Download **Google Sans Flex** from Google Fonts.
2. Save `GoogleSansFlex.ttf` next to the project, or in `./fonts/`.
3. Or pass any `.ttf` path via the `-f` flag.

The converter (`resolve_font`) looks for the font at the path given on the CLI,
then `./GoogleSansFlex.ttf`, then `./fonts/GoogleSansFlex.ttf`. It always embeds
the file as `fonts/GoogleSansFlex.ttf` inside the EPUB, so the `@font-face` URL
stays correct. If no font is found, it warns and falls back to the reader's system
font — the build still succeeds.

---

## Synopsis

```bash
md2epub [-h] [-o OUTPUT] [-t TITLE] [-f FONT] files [files ...]
```

Convert one or more Markdown files to a single EPUB.

**Positional arguments:**

- `files` — Markdown files, in reading order

**Options:**

- `-h, --help` — show this help message and exit
- `-o OUTPUT, --output OUTPUT` — output `.epub` path (default: `output.epub`)
- `-t TITLE, --title TITLE` — book title (default: `My Book`)
- `-f FONT, --font FONT` — path to a `.ttf` font to embed (default: `GoogleSansFlex.ttf`)

---

## Register a Global CLI

Install the package as a `uv` tool. This builds it and puts a `md2epub` executable
on your PATH, so you can run it from **any** folder.

```bash
uv tool install --python 3.12 .
```

To pick up code changes later, reinstall:

```bash
uv tool install --python 3.12 --reinstall .
```

`--python 3.12` (or any version satisfying `requires-python >= 3.11`) is optional
if your default Python is fine; it is shown here so the version is explicit.

---

## Run the Converter

**Order matters** for multi-file builds. Two ways to set it:

**Option 1 — explicit order.** List files in the exact reading order:

```bash
md2epub 00_README.md 01_PRD.md 02_SYSTEM-DESIGN.md -o icm.epub -t "ICM Documentation"
```

**Option 2 — numeric prefixes.** Name files `00_…`, `01_…`, `02_…` and let the
shell expand and sort them:

```bash
md2epub raw/*.md -o icm.epub -t "ICM Documentation"
```

**Flags:**

- `-o / --output` : output `.epub` path (default `output.epub`).
- `-t / --title`  : book title (default `My Book`).
- `-f / --font`   : path to a `.ttf` font to embed (default `GoogleSansFlex.ttf`).

Each file becomes one chapter. Titles come from the first `# Heading 1` in the
file, falling back to a prettified filename when there is none.

---

## How it works

1. **Mermaid rendering.** Because the `codehilite` extension strips the
   `language-mermaid` class from code fences, the raw ```` ```mermaid ```` blocks
   are extracted *before* Markdown conversion, swapped for a `<p id='mermaid-N'>`
   placeholder, and rendered to SVG via Kroki (zlib-compressed, url-safe base64
   payload). Each fetched SVG is injected back at its placeholder, and the call
   retries with backoff so a transient Kroki timeout doesn't drop a diagram.
2. **Images.** Inline `![](file.png)` references resolved to local files are read
   and embedded as EPUB image items; the Mermaid tags are tagged with
   `data_md2epub="mermaid"` so they are not re-processed as local images.
3. **Readability & font.** `resolve_font` finds the TTF at the path given on the
   CLI, then `./GoogleSansFlex.ttf`, then `./fonts/GoogleSansFlex.ttf`; the found
   file is always embedded as `fonts/GoogleSansFlex.ttf`. A stylesheet is built
   with or without the matching `@font-face` rule, applied to `body` and headers,
   with e-reader-friendly `line-height` (`1.6`) and margins.
4. **Code fences.** `codehilite` tags code blocks with Pygments classes; the
   matching Pygments CSS is extracted and embedded so code looks like it would in
   an IDE or on GitHub.
5. **Structure.** Each file yields an `EpubHtml` chapter wired to the shared
   stylesheet; the spine (`["nav"] + chapters`) fixes reading order and the TOC
   mirrors it.
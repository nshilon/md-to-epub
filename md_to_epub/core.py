import base64
import os
import re
import time
import zlib

import markdown
import requests
from bs4 import BeautifulSoup
from ebooklib import epub
from pygments.formatters import HtmlFormatter

MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}


def encode_kroki(text):
    compressed = zlib.compress(text.encode("utf-8"), 9)
    return base64.urlsafe_b64encode(compressed).decode("ascii")


def fetch_mermaid_svg(mermaid_text, retries=3, timeout=60):
    payload = encode_kroki(mermaid_text)
    url = f"https://kroki.io/mermaid/svg/{payload}"
    last = None
    for attempt in range(retries):
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
            return response.content
        except Exception as e:
            last = e
            print(f"    * retry {attempt + 1}/{retries}: {e}")
            time.sleep(2 * (attempt + 1))
    raise last


def strip_frontmatter(text):
    if text.startswith("---"):
        m = re.match(r"^---\n.*?\n---\n", text, re.DOTALL)
        if m:
            return text[m.end() :]
    return text


def extract_mermaid(text):
    blocks = []
    pattern = re.compile(r"```mermaid\n(.*?)\n```", re.DOTALL)

    def repl(m):
        idx = len(blocks)
        blocks.append(m.group(1))
        return f"\n\n<p id='mermaid-{idx}'></p>\n\n"

    new_text = pattern.sub(repl, text)
    return blocks, new_text


def title_from(soup, md_file):
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(strip=True)
    base = os.path.splitext(os.path.basename(md_file))[0]
    return base.replace("-", " ").replace("_", " ").title()


FONT_FACE = """
@font-face {
    font-family: 'Google Sans Flex';
    src: url('fonts/GoogleSansFlex.ttf');
    font-weight: normal;
    font-style: normal;
}
"""

CSS_TEMPLATE = """{font_face}
body {{
    {body_font}
    line-height: 1.6;
    color: #2c2c2c;
    margin: 4%;
    font-size: 1.1em;
}}
h1, h2, h3, h4 {{
    {head_font}
    font-weight: bold;
    color: #1a1a1a;
    margin-top: 1.5em;
    margin-bottom: 0.5em;
}}
p {{ margin-bottom: 1em; }}
pre.codehilite {{
    background-color: #f6f8fa;
    padding: 1em;
    border-radius: 6px;
    overflow-x: auto;
    font-family: 'Courier New', Courier, monospace;
    font-size: 0.9em;
    line-height: 1.4;
}}
code {{
    background-color: #f6f8fa;
    padding: 0.2em 0.4em;
    border-radius: 3px;
    font-size: 0.9em;
}}
table {{ border-collapse: collapse; width: 100%; margin-bottom: 1em; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
th {{ background-color: #f2f2f2; }}
img {{ max-width: 100%; height: auto; }}
{pygments_css}
"""


def build_css(font_ok):
    pygments_css = HtmlFormatter(style="default").get_style_defs(".codehilite")
    if font_ok:
        font_face = FONT_FACE
        font = "font-family: 'Google Sans Flex', sans-serif;"
        return CSS_TEMPLATE.format(
            font_face=font_face,
            body_font=font,
            head_font=font,
            pygments_css=pygments_css,
        )
    return CSS_TEMPLATE.format(
        font_face="",
        body_font="font-family: sans-serif;",
        head_font="font-family: sans-serif;",
        pygments_css=pygments_css,
    )


def process_chapter(md_file, book, font_item, style_item, chap_idx):
    with open(md_file, "r", encoding="utf-8") as f:
        raw = strip_frontmatter(f.read())

    mermaid_blocks, placeholdered = extract_mermaid(raw)

    html_content = markdown.markdown(
        placeholdered,
        extensions=["fenced_code", "codehilite", "tables", "attr_list"],
    )
    soup = BeautifulSoup(html_content, "html.parser")
    title = title_from(soup, md_file)
    base_dir = os.path.dirname(os.path.abspath(md_file))

    for idx, mermaid_text in enumerate(mermaid_blocks):
        tag = soup.find("p", id=f"mermaid-{idx}")
        if tag is None:
            continue
        try:
            svg_data = fetch_mermaid_svg(mermaid_text)
            img_filename = f"image/mermaid_{chap_idx}_{idx}.svg"
            img_item = epub.EpubItem(
                uid=f"image_{chap_idx}_{idx}",
                file_name=img_filename,
                media_type="image/svg+xml",
                content=svg_data,
            )
            book.add_item(img_item)
            img_tag = soup.new_tag(
                "img",
                src=img_filename,
                alt="Mermaid Diagram",
                style="max-width: 100%; height: auto; display: block; margin: 1em auto;",
                data_md2epub="mermaid",
            )
            tag.replace_with(img_tag)
        except Exception as e:
            print(f"    ! diagram {idx} in {md_file} failed: {e}")

    for img_idx, img_tag in enumerate(soup.find_all("img")):
        if "data_md2epub" in img_tag.attrs:
            continue
        src = img_tag.get("src")
        if not src or src.startswith(("http://", "https://", "data:")):
            continue
        abs_path = os.path.normpath(os.path.join(base_dir, src))
        if not os.path.isfile(abs_path):
            print(f"    ! missing image {src} referenced in {md_file}")
            continue
        ext = os.path.splitext(abs_path)[1].lower()
        media = MEDIA_TYPES.get(ext, "application/octet-stream")
        img_filename = f"image/img_{chap_idx}_{img_idx}{ext}"
        with open(abs_path, "rb") as f:
            data = f.read()
        img_item = epub.EpubItem(
            uid=f"img_{chap_idx}_{img_idx}",
            file_name=img_filename,
            media_type=media,
            content=data,
        )
        book.add_item(img_item)
        img_tag["src"] = img_filename

    file_name = f"chap_{chap_idx:02d}.xhtml"
    chapter = epub.EpubHtml(
        title=title,
        file_name=file_name,
        lang="en",
        content=(
            f"<html><head><title>{title}</title>"
            f"<link rel='stylesheet' href='style/nav.css' type='text/css'></head>"
            f"<body>{soup!s}</body></html>"
        ),
    )
    chapter.add_item(style_item)
    book.add_item(chapter)
    print(f"    [{chap_idx + 1}] {md_file} -> {title}")
    return chapter, title


def resolve_font(font_path):
    """Look for the font at the given path, then . and ./fonts (default name)."""
    candidates = [font_path]
    if not os.path.isabs(font_path):
        candidates += [
            os.path.join(".", font_path),
            os.path.join("fonts", font_path),
        ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def create_epub(
    md_files, epub_file, book_title="My Book", font_path="GoogleSansFlex.ttf"
):
    book = epub.EpubBook()
    book.set_identifier("md2epub-000001")
    book.set_title(book_title)
    book.set_language("en")

    font_ok = False
    resolved = resolve_font(font_path)
    if resolved:
        with open(resolved, "rb") as f:
            font_item = epub.EpubItem(
                uid="font_google_sans",
                file_name="fonts/GoogleSansFlex.ttf",
                media_type="font/ttf",
                content=f.read(),
            )
        book.add_item(font_item)
        font_ok = True
        print(f"Font embedded from: {resolved}")
    else:
        font_item = None
        print("Warning: font not found; using system fonts.")

    css = build_css(font_ok)
    style_item = epub.EpubItem(
        uid="style_nav",
        file_name="style/nav.css",
        media_type="text/css",
        content=css.encode("utf-8"),
    )
    book.add_item(style_item)

    chapters = []
    toc = []
    for chap_idx, md_file in enumerate(md_files):
        print(f"Processing {md_file}")
        chapter, title = process_chapter(md_file, book, font_item, style_item, chap_idx)
        file_name = f"chap_{chap_idx:02d}.xhtml"
        chapters.append(chapter)
        toc.append(epub.Link(file_name, title, f"chap_{chap_idx:02d}"))

    book.toc = tuple(toc)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav"] + chapters

    epub.write_epub(epub_file, book, {})
    print(f"\nCreated: {epub_file}")
    return epub_file

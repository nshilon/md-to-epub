import argparse
import sys

from md_to_epub.core import create_epub


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="md2epub",
        description="Convert one or more Markdown files to a single EPUB.",
    )
    parser.add_argument("files", nargs="+", help="Markdown files, in reading order")
    parser.add_argument(
        "-o", "--output", default="output.epub", help="Output EPUB path"
    )
    parser.add_argument("-t", "--title", default="My Book", help="Book title")
    parser.add_argument(
        "-f",
        "--font",
        default="GoogleSansFlex.ttf",
        help="Path to a .ttf font to embed (default: GoogleSansFlex.ttf)",
    )
    args = parser.parse_args(argv)
    create_epub(args.files, args.output, args.title, args.font)


if __name__ == "__main__":
    sys.exit(main())

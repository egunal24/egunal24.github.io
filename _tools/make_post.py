#!/usr/bin/env python3
"""Turn an Obsidian note into an earthworld blog post.

    python3 _tools/make_post.py "/path/to/Vault/My Note.md"

Creates blog/YYYY-MM-DD.html from _tools/post-template.html and adds a link
to it at the top of the list on blog/index.html. Nothing is committed or pushed.

Options:
    --title "..."      post title (default: the note's file name)
    --date YYYY-MM-DD  post date (default: today)
    --force            overwrite an existing post for that date (e.g. after editing the note)
    --dry-run          print the converted HTML instead of writing files

Needs pandoc (brew install pandoc).
"""
import argparse
import datetime
import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / '_tools'
BLOG = ROOT / 'blog'
MARKER = '<!-- posts: newest first (added by _tools/make_post.py) -->'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']

# Obsidian is close to CommonMark: add wiki links and Obsidian's default of
# treating single newlines as line breaks. (==highlights== are handled below,
# since pandoc's CommonMark reader has no extension for them.)
PANDOC_FORMAT = 'commonmark_x+wikilinks_title_after_pipe+hard_line_breaks'

CODE = re.compile(r'(```.*?```|~~~.*?~~~|`[^`\n]+`)', re.S)
HIGHLIGHT = re.compile(r'==(?=\S)(.+?)(?<=\S)==')


def highlights_to_mark(markdown: str) -> str:
    """==text== -> <mark>text</mark>, leaving code blocks and `inline code` alone."""
    parts = CODE.split(markdown)
    for i in range(0, len(parts), 2):  # even indexes are outside code
        parts[i] = HIGHLIGHT.sub(r'<mark>\1</mark>', parts[i])
    return ''.join(parts)


def convert(markdown: str) -> str:
    markdown = re.sub(r'%%.*?%%', '', markdown, flags=re.S)  # Obsidian %% comments %%
    markdown = highlights_to_mark(markdown)
    result = subprocess.run(
        ['pandoc', '-f', PANDOC_FORMAT, '-t', 'html', '--wrap=none',
         '--shift-heading-level-by=1',  # note's "# Heading" becomes <h2>; the post title is <h1>
         '--lua-filter', str(TOOLS / 'obsidian.lua')],
        input=markdown, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f'pandoc failed:\n{result.stderr}')
    return result.stdout.strip()


def add_to_index(filename: str, link_text: str) -> None:
    index_path = BLOG / 'index.html'
    lines = index_path.read_text(encoding='utf-8').split('\n')
    marker_at = next((i for i, line in enumerate(lines) if MARKER in line), None)
    if marker_at is None:
        sys.exit(f'Could not find the marker comment in blog/index.html:\n  {MARKER}')
    item = f'          <li><a href="{filename}">{link_text}</a></li>'
    # Drop an existing entry for this file so re-publishing doesn't duplicate it.
    lines = [line for i, line in enumerate(lines)
             if i <= marker_at or f'href="{filename}"' not in line]
    lines.insert(marker_at + 1, item)
    index_path.write_text('\n'.join(lines), encoding='utf-8')


def main() -> None:
    ap = argparse.ArgumentParser(description='Turn an Obsidian note into an earthworld blog post.')
    ap.add_argument('note', type=Path, help='path to the .md note')
    ap.add_argument('--title', help="post title (default: the note's file name)")
    ap.add_argument('--date', help='YYYY-MM-DD (default: today)')
    ap.add_argument('--force', action='store_true', help='overwrite an existing post for that date')
    ap.add_argument('--dry-run', action='store_true', help='print the converted HTML, write nothing')
    args = ap.parse_args()

    if not shutil.which('pandoc'):
        sys.exit('pandoc not found. Install it with: brew install pandoc')
    note = args.note.expanduser()
    if not note.is_file():
        sys.exit(f'No such note: {note}')

    date = datetime.date.fromisoformat(args.date) if args.date else datetime.date.today()
    pretty_date = f'{date.day} {MONTHS[date.month - 1]} {date.year}'
    title = args.title or note.stem
    out = BLOG / f'{date.isoformat()}.html'

    content = convert(note.read_text(encoding='utf-8'))
    if args.dry_run:
        print(content)
        return

    if out.exists() and not args.force:
        sys.exit(f'{out.relative_to(ROOT)} already exists. '
                 'Use --force to overwrite it, or --date for a different day.')

    template = (TOOLS / 'post-template.html').read_text(encoding='utf-8')
    page = (template
            .replace('{{TITLE}}', html.escape(title))
            .replace('{{DATE}}', pretty_date)
            .replace('{{CONTENT}}', content))  # last, so text in the note can't hit a placeholder
    out.write_text(page, encoding='utf-8')
    add_to_index(out.name, f'{pretty_date}: {html.escape(title)}')

    print(f'Wrote {out.relative_to(ROOT)} and added it to blog/index.html')


if __name__ == '__main__':
    main()

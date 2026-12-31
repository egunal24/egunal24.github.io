#!/usr/bin/env python3
"""Turn an Obsidian note into an earthworld blog post (or, with --m, a standalone page).

    python3 _tools/make_post.py "/path/to/Vault/My Note.md"

Creates blog/YYYY-MM-DD.html from _tools/post-template.html and adds a link
to it at the top of the list on blog/index.html. Nothing is committed or pushed.

Embeds are resolved against the vault (the folder above the note that has .obsidian/):
    ![[Other Note]], ![[Note#Heading]], ![[Note#^block-id]]  -> that text, in a quote-style box
    ![[picture.webp|400]]                                    -> taken from the vault's bin/ folder (or
                                                                anywhere else in the vault) and copied
                                                                to blog/media/YYYY-MM-DD/
    [[Other Note]] links                                     -> numbered references at the end

Manual mode makes a standalone page instead of a blog post:

    python3 _tools/make_post.py "/path/to/Vault/Games.md" --m 2027/games

writes 2027/games/index.html (images go to 2027/games/media/). The blog index
is not touched and no date is shown unless you pass --date. A page inside
another folder (2027/games) gets a back-arrow button linking to its parent.

Options:
    --title "..."      post title (default: the note's file name)
    --date YYYY-MM-DD  post date (default: today; in manual mode, no date shown)
    --m FOLDER         manual mode: write FOLDER/index.html (FOLDER is relative to the site root)
    --force            overwrite an existing post/page (e.g. after editing the note)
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
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / '_tools'
BLOG = ROOT / 'blog'
MARKER = '<!-- posts: newest first (added by _tools/make_post.py) -->'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']

# Obsidian is close to CommonMark: add wiki links and Obsidian's default of
# treating single newlines as line breaks, and make bare URLs clickable as
# Obsidian does. (==highlights== and ^[inline notes] are handled below,
# since pandoc's CommonMark reader has no extension for them.)
PANDOC_FORMAT = 'commonmark_x+wikilinks_title_after_pipe+hard_line_breaks+autolink_bare_uris'

CODE = re.compile(r'(```.*?```|~~~.*?~~~|`[^`\n]+`)', re.S)
HIGHLIGHT = re.compile(r'==(?=\S)(.+?)(?<=\S)==')
FRONTMATTER = re.compile(r'\A---\n.*?\n---[ \t]*(\n|\Z)', re.S)
COMMENT = re.compile(r'%%.*?%%', re.S)
BLOCK_ID = re.compile(r'[ \t]+\^[A-Za-z0-9-]+[ \t]*$|^[ \t]*\^[A-Za-z0-9-]+[ \t]*$', re.M)

IMAGE_EXTS = ('png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'avif', 'bmp')
# Spaces (including non-breaking ones) around the "|" are allowed, as in Obsidian: ![[pic.webp | 140]]
IMAGE_EMBED = re.compile(r'!\[\[[^\S\n]*([^\]|#]+?\.(?:' + '|'.join(IMAGE_EXTS) + r'))[^\S\n]*(?:\|([^\]]*))?\]\]', re.I)
# Folder in the vault where pasted images live; images are looked up here first
ATTACHMENTS = 'bin'
# A note embed on a line of its own, possibly inside a quote/callout ("> ![[Note]]")
NOTE_EMBED_LINE = re.compile(r'^((?:[ \t]*>[ \t]?)*)[ \t]*!\[\[([^\]|#]+)(#[^\]|]*)?(?:\|[^\]]*)?\]\][ \t]*$', re.M)
ANY_EMBED = re.compile(r'!\[\[([^\]]*)\]\]')
HEADING = re.compile(r'^(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$')
MAX_EMBED_DEPTH = 3


def escape_md(text: str) -> str:
    return re.sub(r'([\\`*_\[\]{}<>#|!~=])', r'\\\1', text)


class Vault:
    """Finds notes and attachments by name, the way Obsidian resolves [[links]]."""

    def __init__(self, root: Path):
        self.root = root
        self.by_name = defaultdict(list)   # "note.md", "note", "img.png" -> paths
        self.by_path = {}                  # "folder/note.md", "folder/note" -> path
        for p in root.rglob('*'):
            rel = p.relative_to(root)
            if not p.is_file() or rel.parts[0] in ('.obsidian', '.trash', '.git'):
                continue
            keys = [p.name.lower()]
            rel_key = rel.as_posix().lower()
            self.by_path[rel_key] = p
            if p.suffix.lower() == '.md':
                keys.append(p.stem.lower())
                self.by_path[rel_key[:-3]] = p
            for k in keys:
                self.by_name[k].append(p)

    @staticmethod
    def find_root(note: Path) -> Path:
        for parent in note.resolve().parents:
            if (parent / '.obsidian').is_dir():
                return parent
        return note.resolve().parent

    def find(self, target: str, near: Path):
        key = target.strip().lower()
        if key in self.by_path:
            return self.by_path[key]
        candidates = self.by_name.get(Path(key).name, [])
        if not candidates:
            return None
        # Prefer a file next to the note that embeds it, then the shortest path.
        same_dir = [c for c in candidates if c.parent == near.parent]
        return (same_dir or sorted(candidates, key=lambda c: len(c.parts)))[0]


class Converter:
    def __init__(self, vault: Vault, media_dir: Path, media_url: str, write_media: bool):
        self.vault = vault
        self.media_dir = media_dir
        self.media_url = media_url
        self.write_media = write_media
        self.copied = {}      # source path -> file name in media_dir
        self.inline_notes = []  # ^[inline footnote] texts, emitted as regular footnotes
        self.warnings = []

    # ---------- embeds ----------

    def extract(self, text: str, anchor: str):
        """The part of a note an embed points at: whole note, #Heading section or #^block."""
        text = FRONTMATTER.sub('', text)
        if not anchor:
            return text
        anchor = anchor.lstrip('#')
        lines = text.split('\n')

        if anchor.startswith('^'):
            block_id = re.compile(r'(^|\s)\^' + re.escape(anchor[1:]) + r'\s*$')
            at = next((i for i, line in enumerate(lines) if block_id.search(line)), None)
            if at is None:
                return None
            if lines[at].strip().startswith('^'):          # id on its own line: the block above it
                end, start = at, at
                while start > 0 and lines[start - 1].strip():
                    start -= 1
                return '\n'.join(lines[start:end])
            if re.match(r'\s*([-*+]|\d+[.)])\s', lines[at]):  # a list item: just that item
                return lines[at].lstrip()
            start = at                                        # a paragraph: the lines around it
            while start > 0 and lines[start - 1].strip():
                start -= 1
            return '\n'.join(lines[start:at + 1])

        wanted = anchor.split('#')[-1].strip().lower()       # [[Note#H1#H2]] -> "H2"
        level, start, in_code = None, None, False
        for i, line in enumerate(lines):
            if line.lstrip().startswith(('```', '~~~')):
                in_code = not in_code
            m = None if in_code else HEADING.match(line)
            if not m:
                continue
            if start is None and m.group(2).strip().lower() == wanted:
                level, start = len(m.group(1)), i + 1
            elif start is not None and len(m.group(1)) <= level:
                return '\n'.join(lines[start:i])
        return None if start is None else '\n'.join(lines[start:])

    def note_embed(self, m, source: Path, depth: int, seen: frozenset) -> str:
        prefix, target, anchor = m.group(1), m.group(2).strip(), m.group(3) or ''
        label = f'![[{target}{anchor}]] in {source.name}'
        path = self.vault.find(target, source)
        if path is None or path.suffix.lower() != '.md':
            self.warnings.append(f'Embed not found, left out: {label}')
            return prefix
        if path.name.lower().endswith('.excalidraw.md'):
            self.warnings.append(f'Excalidraw drawings are not supported, left out: {label}')
            return prefix
        if depth >= MAX_EMBED_DEPTH or path in seen:
            self.warnings.append(f'Embed nested too deep or in a loop, left out: {label}')
            return prefix
        part = self.extract(path.read_text(encoding='utf-8'), anchor)
        if part is None:
            self.warnings.append(f'Heading or block not found, left out: {label}')
            return prefix

        inner = self.preprocess(part, path, depth + 1, seen | {path}).strip()
        title = path.stem
        if anchor and not anchor.lstrip('#').startswith('^'):
            title += ' › ' + anchor.lstrip('#').split('#')[-1].strip()
        block = ('::: {.embed}\n'
                 '::: {.embed-title}\n'
                 f'<i class="bi bi-file-earmark-text" aria-hidden="true"></i> {escape_md(title)}\n'
                 ':::\n\n'
                 f'{inner}\n\n'
                 ':::')
        # Keep it inside a quote/callout if the embed line was quoted.
        lines = ['', *block.split('\n'), '']
        return '\n'.join((prefix + line).rstrip() if line or prefix else line for line in lines)

    def image_embed(self, m, source: Path) -> str:
        name, option = m.group(1).strip(), (m.group(2) or '').strip()
        path = (self.vault.by_path.get(f'{ATTACHMENTS}/{name.lower()}')   # <vault>/bin/ first
                or self.vault.find(name, source))                          # then anywhere in the vault
        if path is None:
            self.warnings.append(f'Image not found in {ATTACHMENTS}/ or elsewhere in the vault, '
                                 f'left out: ![[{name}]] in {source.name}')
            return ''
        if path not in self.copied:
            safe = re.sub(r'[^A-Za-z0-9._-]+', '-', path.name).strip('-')
            while safe in self.copied.values():                # different files, same name
                safe = '1-' + safe
            self.copied[path] = safe
            if self.write_media:
                self.media_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, self.media_dir / safe)
        size = re.fullmatch(r'(\d+)(?:x(\d+))?', option)
        alt = path.stem if size or not option else option
        attrs = f'{{width={size.group(1)}}}' if size else ''
        return f'![{escape_md(alt)}]({self.media_url}/{self.copied[path]}){attrs}'

    def inline_footnotes(self, text: str) -> str:
        """Obsidian's ^[inline footnote] -> [^inline-N], with the text added as a normal
        footnote at the end (pandoc's CommonMark reader has no inline notes)."""
        out, i = [], 0
        while (start := text.find('^[', i)) != -1:
            depth, end = 0, start + 1
            while end < len(text):                            # find the matching "]"
                depth += {'[': 1, ']': -1}.get(text[end], 0)
                if depth == 0:
                    break
                end += 1
            if end >= len(text):
                break                                         # unmatched: leave the rest as is
            self.inline_notes.append(' '.join(text[start + 2:end].split()))
            out.append(text[i:start] + f'[^inline-{len(self.inline_notes)}]')
            i = end + 1
        out.append(text[i:])
        return ''.join(out)

    @staticmethod
    def embeds_on_own_lines(markdown: str) -> str:
        """'See ![[Note]] here' -> 'See' / '![[Note]]' / 'here' on separate lines,
        like Obsidian, which always shows an embedded note as its own block."""
        out = []
        for line in markdown.split('\n'):
            prefix, body = re.match(r'((?:[ \t]*>[ \t]?)*)(.*)', line).groups()
            pieces = re.split(r'(!\[\[[^\]]+\]\])', body)
            if len(pieces) == 1 or not (pieces[0].strip() or pieces[-1].strip() or len(pieces) > 3):
                out.append(line)
                continue
            out.extend(prefix + piece.strip() for piece in pieces if piece.strip())
        return '\n'.join(out)

    def other_embed(self, m, source: Path) -> str:
        self.warnings.append(f'Unsupported embed, left out: ![[{m.group(1)}]] in {source.name}')
        return ''

    # ---------- Markdown clean-up before pandoc ----------

    def preprocess(self, markdown: str, source: Path, depth: int = 0, seen: frozenset = frozenset()) -> str:
        markdown = FRONTMATTER.sub('', markdown)
        markdown = COMMENT.sub('', markdown)                  # Obsidian %% comments %%
        parts = CODE.split(markdown)
        for i in range(0, len(parts), 2):                     # even indexes are outside code
            part = self.inline_footnotes(parts[i])
            part = HIGHLIGHT.sub(r'<mark>\1</mark>', part)
            part = BLOCK_ID.sub('', part)                     # ^block-ids aren't shown
            part = IMAGE_EMBED.sub(lambda m: self.image_embed(m, source), part)
            part = self.embeds_on_own_lines(part)
            part = NOTE_EMBED_LINE.sub(lambda m: self.note_embed(m, source, depth, seen), part)
            part = ANY_EMBED.sub(lambda m: self.other_embed(m, source), part)
            parts[i] = part
        return ''.join(parts)

    def convert(self, note: Path) -> str:
        markdown = self.preprocess(note.read_text(encoding='utf-8'), note, seen=frozenset({note}))
        markdown += ''.join(f'\n\n[^inline-{n}]: {text}'
                            for n, text in enumerate(self.inline_notes, 1))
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
    ap.add_argument('--m', '--manual', dest='manual', metavar='FOLDER',
                    help='manual mode: write FOLDER/index.html (relative to the site root), '
                         'leave the blog alone')
    ap.add_argument('--force', action='store_true', help='overwrite an existing post/page')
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

    if args.manual:
        folder = (ROOT / args.manual.strip('/')).resolve()
        if folder == ROOT or ROOT not in folder.parents:
            sys.exit('--m needs a folder inside the site, e.g. --m 2027/games')
        rel = folder.relative_to(ROOT)
        if rel.parts[0].startswith(('_', '.')):
            sys.exit(f'{rel}/ would not be published (folders starting with _ or . are skipped)')
        out = folder / 'index.html'
        media_dir = folder / 'media'
        media_url = 'media'
        root_prefix = '../' * len(rel.parts)
        show_date = bool(args.date)
        # A page inside another section (2027/games) links back to it (2027/).
        back = (f'        <a class="back-link" href="../" aria-label="Back to {html.escape(rel.parent.name)}" '
                f'title="Back to {html.escape(rel.parent.name)}"><i class="bi bi-arrow-left" aria-hidden="true"></i></a>\n'
                if len(rel.parts) > 1 else '')
    else:
        out = BLOG / f'{date.isoformat()}.html'
        media_dir = BLOG / 'media' / date.isoformat()
        media_url = f'media/{date.isoformat()}'
        root_prefix = '../'
        show_date = True
        back = ''

    if out.exists() and not args.force and not args.dry_run:
        hint = '' if args.manual else ', or --date for a different day'
        sys.exit(f'{out.relative_to(ROOT)} already exists. Use --force to overwrite it{hint}.')
    if not args.dry_run and media_dir.exists():
        shutil.rmtree(media_dir)  # re-publishing: drop images the note no longer uses

    vault = Vault(Vault.find_root(note))
    converter = Converter(vault, media_dir, media_url, write_media=not args.dry_run)
    content = converter.convert(note)
    for warning in converter.warnings:
        print(f'warning: {warning}', file=sys.stderr)

    if args.dry_run:
        print(content)
        return

    if show_date:
        header = back + (f'        <h1 class="h3 mb-1">{html.escape(title)}</h1>\n'
                  f'        <p class="small text-body-secondary">{pretty_date}</p>')
    else:
        header = back + f'        <h1 class="h3 mb-3">{html.escape(title)}</h1>'
    template = (TOOLS / 'post-template.html').read_text(encoding='utf-8')
    page = (template
            .replace('{{ROOT}}', root_prefix)
            .replace('{{TITLE}}', html.escape(title))
            .replace('{{HEADER}}', header)
            .replace('{{CONTENT}}', content))  # last, so text in the note can't hit a placeholder
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding='utf-8')

    if args.manual:
        print(f'Wrote {out.relative_to(ROOT)}')
    else:
        add_to_index(out.name, f'{pretty_date}: {html.escape(title)}')
        print(f'Wrote {out.relative_to(ROOT)} and added it to blog/index.html')
    if converter.copied:
        print(f'Copied {len(converter.copied)} image(s) to {media_dir.relative_to(ROOT)}/')


if __name__ == '__main__':
    main()

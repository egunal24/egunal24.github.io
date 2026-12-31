# earthworld

My personal website, live at [egeunal.net](https://egeunal.net). It's plain HTML with Bootstrap, served by GitHub Pages from the `main` branch.

## Layout

| Path | What it is |
|---|---|
| `index.html` | Home page |
| `blog/` | Blog list (`index.html`) and one HTML file per post |
| `career/` | Career page |
| `2027/` | 2027 page, with `games/` and `books/` pages made by the script's manual mode |
| `nsirin23/` | Birthday page |
| `shared/` | `site.css` and `site.js`, used by every page (see below) |
| `images/` | Photos, logo and favicons |
| `_tools/` | Blog post tooling (folders starting with `_` aren't published) |

### Shared files

Every page links `shared/site.css` in its `<head>` and loads `shared/site.js` right after `<body>`:

- `shared/site.css`: the font, text colors, card padding fix, the topographic background (`images/topo.svg`) and the see-through cards. Change these here, not in the pages.
- `shared/site.js`: draws the navbar where its script tag is, and slides the background as you scroll. To add a page to the hamburger menu, add a line to its `menu` list. To change how fast the background moves, edit `speed`.

Styles used by only one page, like the home page's photo grid, stay in that page's own `<style>`. A new page needs the two lines below, with `../` added for each folder level (for example `../shared/site.css` in `career/index.html`):

```html
<link href="shared/site.css" rel="stylesheet">   <!-- in <head>, after Bootstrap -->
<script src="shared/site.js"></script>            <!-- first thing in <body> -->
```

Pages made with `_tools/make_post.py` get both automatically.

## Local preview

Links point at folders (`blog/`, `career/`), which needs a web server to open each folder's `index.html`. To preview locally, run this in the project folder and visit http://localhost:8000:

```sh
python3 -m http.server
```

## Writing blog posts and pages

Posts and pages are written in Obsidian and converted with `_tools/make_post.py`, which keeps the text and turns callouts into icon boxes. It doesn't bring along Obsidian's styling.

### Quick reference

Run these from the project folder:

```sh
# New blog post dated today
python3 _tools/make_post.py "/path/to/vault/My Note.md"

# Redo today's post after editing the note
python3 _tools/make_post.py "/path/to/vault/My Note.md" --force

# Standalone page at /2027/games/ (create, or redo with --force)
python3 _tools/make_post.py "/path/to/vault/Games.md" --m 2027/games --force

# Preview the HTML without writing anything
python3 _tools/make_post.py "/path/to/vault/My Note.md" --dry-run
```

Put the note's path in double quotes and type it plainly, with no backslashes before spaces or `?`: `"/Users/me/Vault/Why?.md"`. Dragging the note from Finder into the terminal pastes a backslash-escaped path instead; use that without quotes, never both. Then preview locally, and commit and push to put it live.

### Requirements

- Python 3
- [Pandoc](https://pandoc.org): `brew install pandoc`

### Publish a note

```sh
python3 _tools/make_post.py "/path/to/vault/My Note.md"
```

This creates `blog/YYYY-MM-DD.html` with today's date and adds a link to it at the top of the list on `blog/index.html`. Commit and push to put it live.

| Option | Effect |
|---|---|
| `--title "..."` | Post title. Defaults to the note's file name. |
| `--date YYYY-MM-DD` | Post date. Defaults to today. |
| `--m FOLDER` | Manual mode: write `FOLDER/index.html` instead of a blog post (see below). |
| `--force` | Overwrite an existing post for that date, e.g. after editing the note. Its link is updated, not duplicated. |
| `--dry-run` | Print the converted HTML without writing any files. |

Posts are named after their date, so there can only be one post per day.

### Make a standalone page (manual mode)

The same converter can make an ordinary page that isn't a blog post:

```sh
python3 _tools/make_post.py "/path/to/vault/Games.md" --m 2027/games
```

This writes `2027/games/index.html` (the page is at `/2027/games/`), with the same look as a post. The blog list isn't touched and no date is shown unless you pass `--date`. A page inside another folder, like `2027/games`, gets a small back-arrow button linking to its parent folder. Images go to `2027/games/media/`. The folder is relative to the site root and can be any depth. Use `--force` to regenerate the page after editing the note, and `--title` to change its heading. Folders starting with `_` or `.` are refused because GitHub Pages wouldn't publish them.

### How notes are converted

| Obsidian | On the site |
|---|---|
| Text, headings, lists, tables, code, `- [ ]` tasks, footnotes | Kept |
| `==highlight==` | `<mark>` highlight |
| `^[inline footnote]` | Regular footnote at the end of the post |
| Bare URLs | Clickable links, as in Obsidian |
| `> [!warning] Title` callouts | Box with a matching [Bootstrap Icon](https://icons.getbootstrap.com) and colored border |
| `[[Note]]` / `[[Note\|text]]` / `[[Note#Heading]]` | The text, plus a numbered reference to a "Referenced notes" list at the end |
| `![[Note]]`, `![[Note#Heading]]`, `![[Note#^block-id]]` | That note, section or block pulled in from the vault, in a quote-style box with its name |
| `![[image.webp]]`, `![[image.webp\|400]]` | Taken from the vault's `bin/` folder (or anywhere else in the vault if it isn't there), copied to `blog/media/YYYY-MM-DD/` (or the page's `media/` in manual mode) and shown, at the given width if there is one |
| `^block-ids`, `%% comments %%`, frontmatter | Removed |
| Single line breaks | Kept as line breaks, as in Obsidian |

Embeds are looked up in the vault the note belongs to (the folder above it that contains `.obsidian/`), the same way Obsidian resolves names. Anything that can't be shown, such as a missing note or an Excalidraw drawing, is left out with a `warning:` line in the terminal. Re-running with `--force` replaces that post's `blog/media/` folder, so images the note no longer uses are removed.

### Files

- `_tools/make_post.py`: the script
- `_tools/obsidian.lua`: Pandoc filter for callouts, wiki links and embeds
- `_tools/post-template.html`: page layout for posts and manual pages. The script fills in `{{TITLE}}`, `{{HEADER}}` (title and date), `{{CONTENT}}` and `{{ROOT}}` (the `../` prefix back to the site root, which depends on how deep the page is).
- `blog/post.css`: styles shared by all posts and manual pages (code blocks, syntax colors, tables, footnotes, callouts). Edits apply to existing posts without regenerating them.

The blog list must keep this comment inside its `<ul>`, because the script adds new links right below it:

```html
<!-- posts: newest first (added by _tools/make_post.py) -->
```

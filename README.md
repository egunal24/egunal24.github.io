# earthworld

My personal website, live at [egeunal.net](https://egeunal.net). It's plain HTML with Bootstrap, served by GitHub Pages from the `main` branch.

## Layout

| Path | What it is |
|---|---|
| `index.html` | Home page |
| `blog/` | Blog list (`index.html`) and one HTML file per post |
| `career/` | Career page |
| `nsirin23/` | Birthday page |
| `images/` | Photos, logo and favicons |
| `_tools/` | Blog post tooling (folders starting with `_` aren't published) |

Links point at folders (`blog/`, `career/`), which needs a web server to open each folder's `index.html`. To preview locally, run this in the project folder and visit http://localhost:8000:

```sh
python3 -m http.server
```

## Writing a blog post

Posts are written in Obsidian and converted with a script that keeps the text and turns callouts into icon boxes. It doesn't bring along Obsidian's styling.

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
| `--force` | Overwrite an existing post for that date, e.g. after editing the note. Its link is updated, not duplicated. |
| `--dry-run` | Print the converted HTML without writing any files. |

Posts are named after their date, so there can only be one post per day.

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
| `![[image.webp]]`, `![[image.webp\|400]]` | Copied to `blog/media/YYYY-MM-DD/` and shown, at the given width if there is one |
| `^block-ids`, `%% comments %%`, frontmatter | Removed |
| Single line breaks | Kept as line breaks, as in Obsidian |

Embeds are looked up in the vault the note belongs to (the folder above it that contains `.obsidian/`), the same way Obsidian resolves names. Anything that can't be shown, such as a missing note or an Excalidraw drawing, is left out with a `warning:` line in the terminal. Re-running with `--force` replaces that post's `blog/media/` folder, so images the note no longer uses are removed.

### Files

- `_tools/make_post.py`: the script
- `_tools/obsidian.lua`: Pandoc filter for callouts, wiki links and embeds
- `_tools/post-template.html`: page layout for posts. `{{TITLE}}`, `{{DATE}}` and `{{CONTENT}}` are filled in by the script.
- `blog/post.css`: styles shared by all posts (code blocks, syntax colors, tables, footnotes, callouts). Edits apply to existing posts without regenerating them.

The blog list must keep this comment inside its `<ul>`, because the script adds new links right below it:

```html
<!-- posts: newest first (added by _tools/make_post.py) -->
```

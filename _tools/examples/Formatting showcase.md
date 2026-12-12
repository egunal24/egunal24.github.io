---
tags: [test, showcase]
note: This frontmatter is removed from the post.
---
This post shows everything the Obsidian → HTML converter supports. The Markdown source is in `_tools/examples/Formatting showcase.md`.

%% This Obsidian comment won't appear on the site. %%

# Text

Plain text with **bold**, *italic*, ***bold italic***, ~~strikethrough~~, ==highlighted text== and `inline code`.
A single line break, like this one, stays a line break, just as in Obsidian.

An external link: [Pandoc](https://pandoc.org). A wiki link like [[Some Other Note]] or [[Some Other Note|one with an alias]] becomes plain text, and an embed (below this line) disappears entirely.
![[an-embedded-image.png]]

Emoji pass straight through: 🚁 🌍 🎸

## Smaller heading

### Even smaller heading

# Lists

- An unordered list
- With a second item
    - And a nested item
    - And another

1. An ordered list
2. Second item
    1. Nested ordered item

- [ ] A task that's not done
- [x] A task that's done

# Quotes and callouts

> A plain blockquote. Good for quoting someone.

> [!note]
> A note callout with the default title.

> [!info] Info with a custom title
> Callouts can have their own title on the first line.

> [!tip] Tip
> Green ones: tip, hint, important, success, check, done.

> [!success]
> This worked.

> [!question] Question
> Grey ones: question, help, faq, example, quote, cite, abstract, summary, tldr.

> [!warning] Warning
> Yellow ones: warning, caution, attention.

> [!danger] Danger
> Red ones: failure, fail, missing, danger, error, bug.

> [!bug]
> Bugs get their own icon.

> [!example] A longer callout
> Callouts can hold more than one paragraph.
>
> - and lists
> - and `inline code`

> [!quote] Someone, somewhere
> A quote callout with the source as its title.

# Code

```python
def forecast(power_plant: str, hours: int = 24) -> list[float]:
    """Predict a plant's output for the next few hours."""
    readings = load_readings(power_plant)  # most recent data
    return [model.predict(r) for r in readings[-hours:]]
```

```javascript
const lightbox = document.getElementById('lightbox');
lightbox.addEventListener('click', () => lightbox.close());
```

```bash
python3 _tools/make_post.py "My Note.md" --dry-run
```

```lua
local function greet(name)
  return 'Hello, ' .. name .. '!'
end
```

```
A code block without a language: no colors, same font.
```

# Tables

| Helicopter | Downloads | Notes |
|:---|---:|:---:|
| Alouette 2 | 12,000 | volcano photo |
| H125 | 9,500 | flies over forests |
| Seahawk | 15,000 | rescue livery |

# Footnotes

Footnotes collect at the end of the post.[^1] You can have several.[^2]

---

A horizontal rule sits above this line.

[^1]: This is the first footnote.
[^2]: And this is the second, with a [link](https://pandoc.org) in it.

-- Pandoc Lua filter: Obsidian-flavoured Markdown -> plain HTML for earthworld.
--   * > [!type] Title    callouts  -> <div class="callout callout-type"> with a Bootstrap Icon
--   * [[Note]] / [[Note|text]]     -> the text plus a numbered reference, listed at the end
--   * ![[embed]]                   -> removed (make_post.py resolves the ones it supports first)

-- Obsidian callout type -> Bootstrap Icons name (https://icons.getbootstrap.com)
local ICONS = {
  note = 'pencil',
  abstract = 'clipboard', summary = 'clipboard', tldr = 'clipboard',
  info = 'info-circle',
  todo = 'check-circle',
  tip = 'fire', hint = 'fire', important = 'fire',
  success = 'check-lg', check = 'check-lg', done = 'check-lg',
  question = 'question-circle', help = 'question-circle', faq = 'question-circle',
  warning = 'exclamation-triangle', caution = 'exclamation-triangle', attention = 'exclamation-triangle',
  failure = 'x-circle', fail = 'x-circle', missing = 'x-circle',
  danger = 'lightning-charge', error = 'lightning-charge',
  bug = 'bug',
  example = 'list-ul',
  quote = 'quote', cite = 'quote',
}

local function is_break(el)
  return el.t == 'SoftBreak' or el.t == 'LineBreak'
end

local function callout(kind, title, body)
  kind = kind:lower()
  if #title == 0 then
    title = pandoc.List { pandoc.Str(kind:sub(1, 1):upper() .. kind:sub(2)) }
  end
  local icon = ICONS[kind] or 'pencil'
  local head = pandoc.List {
    pandoc.RawInline('html', '<i class="bi bi-' .. icon .. '" aria-hidden="true"></i> '),
    pandoc.Strong(title),
  }
  local blocks = pandoc.List { pandoc.Div(pandoc.Plain(head), pandoc.Attr('', { 'callout-title' })) }
  blocks:extend(body)
  return pandoc.Div(blocks, pandoc.Attr('', { 'callout', 'callout-' .. kind }))
end

-- > [!type]± Optional title
-- > body...
function BlockQuote(bq)
  local first = bq.content[1]
  if not first or first.t ~= 'Para' then return nil end
  local inl = first.content

  -- Read the "[!type]" marker: everything up to the first space or line break.
  local i, marker = 1, ''
  while i <= #inl and inl[i].t ~= 'Space' and not is_break(inl[i]) do
    marker = marker .. pandoc.utils.stringify(inl[i])
    i = i + 1
  end
  local kind = marker:match('^%[!([%w_-]+)%][+-]?$')
  if not kind then return nil end

  -- Rest of the first line is the title.
  if i <= #inl and inl[i].t == 'Space' then i = i + 1 end
  local title = pandoc.List {}
  while i <= #inl and not is_break(inl[i]) do
    title:insert(inl[i])
    i = i + 1
  end
  i = i + 1 -- skip the line break

  -- Anything after the first line, plus the following blocks, is the body.
  local body, rest = pandoc.List {}, pandoc.List {}
  for j = i, #inl do rest:insert(inl[j]) end
  if #rest > 0 then body:insert(pandoc.Para(rest)) end
  for j = 2, #bq.content do body:insert(bq.content[j]) end

  return callout(kind, title, body)
end

-- Newer Pandoc versions already turn GitHub-style "> [!NOTE]" into a Div; restyle those too.
local ALERTS = { note = true, tip = true, important = true, warning = true, caution = true }
function Div(div)
  local kind = div.classes[1]
  local first = div.content[1]
  if kind and ALERTS[kind] and first and first.t == 'Div' and first.classes:includes('title') then
    local body = pandoc.List {}
    for j = 2, #div.content do body:insert(div.content[j]) end
    return callout(kind, pandoc.List {}, body)
  end
end

local function is_wikilink(el)
  return (el.t == 'Link' or el.t == 'Image')
    and (el.classes:includes('wikilink') or el.title == 'wikilink')
end

-- Wiki links become numbered references, listed at the end of the post.
local refs, ref_number = pandoc.List {}, {}

local function url_decode(s)
  return (s:gsub('%%(%x%x)', function(h) return string.char(tonumber(h, 16)) end))
end

local function html_escape(s)
  return (s:gsub('&', '&amp;'):gsub('<', '&lt;'):gsub('>', '&gt;'):gsub('"', '&quot;'))
end

-- "Note#Heading" -> "Note › Heading"; "Note#^block" -> "Note"
local function display_name(target)
  local name = target:gsub('#%^.*$', '')
  name = name:gsub('#', ' › ')
  return name
end

local function reference(target)
  if not ref_number[target] then
    refs:insert(target)
    ref_number[target] = #refs
  end
  local n = ref_number[target]
  return pandoc.RawInline('html', string.format('<sup class="ref"><a href="#ref-%d">%d</a></sup>', n, n))
end

-- [[Note|text]] -> text + reference number; leftover ![[embed]] -> nothing
-- (make_post.py already turned the embeds it understands into content)
function Inlines(inls)
  local out = pandoc.List {}
  for _, el in ipairs(inls) do
    if is_wikilink(el) then
      local prev = out[#out]
      if el.t == 'Image' then
        -- embed parsed as an image: drop it
      elseif prev and prev.t == 'Str' and prev.text:sub(-1) == '!' then
        -- embed parsed as "!" + link: drop both
        prev.text = prev.text:sub(1, -2)
        if prev.text == '' then out:remove() end
      else
        local target = url_decode(el.target)
        if pandoc.utils.stringify(el.content) == target then
          out:insert(pandoc.Str(display_name(target)))   -- no alias: show it like Obsidian does
        else
          out:extend(el.content)                         -- [[Note|alias]]: show the alias
        end
        out:insert(reference(target))
      end
    else
      out:insert(el)
    end
  end
  return out
end

-- Append the reference list after the post's content.
function Pandoc(doc)
  if #refs == 0 then return nil end
  local items = {}
  for i, target in ipairs(refs) do
    items[#items + 1] = string.format('<li id="ref-%d">%s</li>', i, html_escape(display_name(target)))
  end
  doc.blocks:insert(pandoc.RawBlock('html',
    '<section class="references">\n<hr />\n<p class="references-title">Referenced notes</p>\n<ol>\n'
    .. table.concat(items, '\n') .. '\n</ol>\n</section>'))
  return doc
end

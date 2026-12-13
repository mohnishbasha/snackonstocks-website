# SnackOnStocks website

Static site for [www.snackonstocks.com](https://www.snackonstocks.com), hosted on GitHub Pages from the `main` branch (root folder). The home page shows the latest edition; every daily stock and crypto newsletter is a blog post under `/blog/YYYY-MM-DD/`.

## Layout

| Path | What it is |
| --- | --- |
| `content/YYYY-MM-DD.json` | Edition metadata: title, summary, ticker (source of truth) |
| `content/YYYY-MM-DD.html` | Edition body: an HTML fragment of `<section class="sec">` blocks (source of truth) |
| `scripts/build.py` | Generates everything below from `content/` (Python 3, standard library only) |
| `index.html`, `blog/`, `feed.xml`, `sitemap.xml`, `robots.txt`, `404.html` | Generated. Do not edit by hand |
| `assets/site.css`, `assets/favicon.svg` | Shared styles and icon |
| `CNAME`, `.nojekyll` | GitHub Pages custom domain and "serve files as they are" |

## Publishing an edition

1. Write `content/YYYY-MM-DD.json` and `content/YYYY-MM-DD.html` for today's date (America/Chicago). Copy the most recent edition as the pattern.
2. Run `python3 scripts/build.py`.
3. Commit everything and push to `main`. GitHub Pages redeploys in a minute or two.

Publishing the same date again replaces that edition.

### `content/YYYY-MM-DD.json`

```json
{
  "title": "Headline for the edition, no trailing period",
  "summary": "One or two sentences, under 220 characters, used on the home page, archive, RSS and link previews.",
  "ticker": [
    {"label": "Stocks", "items": [{"name": "S&P 500", "value": "7,066.17", "change": "+0.28%", "dir": "up"}]},
    {"label": "Crypto", "items": []},
    {"label": "Gold & metals", "items": []},
    {"label": "Forex", "items": []}
  ],
  "ticker_note": "One line of HTML saying which session or time the ticker reflects, with <a class=\"src\" href=\"...\">source links</a>."
}
```

`dir` is `up`, `down` or `flat`. List each ticker item once; the build repeats rows for the scrolling strip.

### `content/YYYY-MM-DD.html`

A fragment only: no `<html>`, `<head>`, `<body>`, `<style>` or `<script>`. Each section is

```html
<section class="sec"><h2>Section title</h2> ... </section>
```

using the existing patterns: `<ol class="list">` of `<li><p class="it"><a href="SOURCE">Headline</a></p><p class="is">Text with <a class="src" href="SOURCE">per Source</a>.</p></li>` for stories, and `<div class="gl">` with `<div class="glcol"><h3>…</h3><table>…</table></div>` for gainers and losers (`class="up"` / `class="dn"` on the % cell).

Editorial rules for the public site:

- Every figure links to the source it came from. Never state a figure from memory.
- Written for a general audience: no reader names, no personal notes, nothing about inboxes or calendars.
- Information only. No buy, sell or hold recommendations and no price targets of our own.

## DNS for the custom domain

- `www` CNAME → `mohnishbasha.github.io`
- Apex `snackonstocks.com` A records → `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153` (GitHub then redirects the apex to `www`)

In the repo: Settings → Pages → Source "Deploy from a branch", branch `main`, folder `/ (root)`; custom domain `www.snackonstocks.com`; tick "Enforce HTTPS" once the certificate is issued.

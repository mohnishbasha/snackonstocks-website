#!/usr/bin/env python3
"""Build the SnackOnStocks static site.

Reads every edition in content/ (YYYY-MM-DD.json metadata + YYYY-MM-DD.html body
fragment) and writes index.html, blog/index.html, blog/<date>/index.html,
feed.xml, sitemap.xml and 404.html at the repo root. Standard library only.

Usage: python3 scripts/build.py
"""
import datetime
import email.utils
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
SITE = "https://www.snackonstocks.com"
NAME = "SnackOnStocks"
TAGLINE = "The daily stock and crypto briefing"
DESCRIPTION = ("A daily newsletter on stocks and crypto: the market close, top gainers and losers, "
               "economic data, forex, metals, earnings calls and the geopolitics moving prices.")
FONT = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600&display=swap" rel="stylesheet">')
INSIDE = [
    ("Markets", "The index closes, VIX, yields, oil, gold and Fed odds, plus bitcoin, ether and ETF flows."),
    ("Gainers & losers", "Top five S&P 500 movers each session, and the crypto top 50 over 24 hours and 7 days."),
    ("Economic data", "Releases against consensus, the week's calendar, and central banks at home and abroad."),
    ("Forex & metals", "The dollar and major pairs, gold, silver, copper and the rare-earth supply chain."),
    ("Earnings calls", "The quotes, figures and guidance worth knowing from the latest reports."),
    ("Geopolitics", "The world developments of the last 24 hours that matter for markets."),
]

esc = html.escape


def load_posts():
    posts = []
    for meta_path in sorted(CONTENT.glob("*.json"), reverse=True):
        date = meta_path.stem
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            sys.exit(f"content/{meta_path.name}: file name must be YYYY-MM-DD.json")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        body_path = CONTENT / f"{date}.html"
        if not body_path.exists():
            sys.exit(f"content/{date}.html is missing")
        for key in ("title", "summary"):
            if not meta.get(key):
                sys.exit(f"content/{meta_path.name}: '{key}' is required")
        meta["date"] = date
        meta["day"] = datetime.date.fromisoformat(date)
        meta["body"] = body_path.read_text(encoding="utf-8")
        posts.append(meta)
    return posts


def long_date(day):
    return f"{day.strftime('%A')} · {day.strftime('%B')} {day.day} {day.year}"


def short_date(day):
    return f"{day.strftime('%b')} {day.day}, {day.year}"


def ticker(post):
    lines = post.get("ticker") or []
    if not lines:
        return ""
    out = ['<div class="tk" role="region" aria-label="Market ticker">']
    for n, line in enumerate(lines):
        items = "".join(
            f'<span class="tk-i"><b>{esc(i["name"])}</b> {esc(i["value"])} '
            f'<em class="{ {"up": "up", "down": "dn"}.get(i.get("dir"), "fl") }">{esc(i["change"])}</em></span>'
            for i in line["items"])
        row = items * 2  # doubled so short rows still fill the strip
        rev = " tk-rev" if n % 2 else ""
        out.append(
            f'<div class="tk-line"><span class="tk-lab">{esc(line["label"])}</span><div class="tk-view">'
            f'<div class="tk-track{rev}"><div class="tk-row">{row}</div>'
            f'<div class="tk-row" aria-hidden="true">{row}</div></div></div></div>')
    out.append("</div>")
    if post.get("ticker_note"):
        out.append(f'<p class="tk-src">{post["ticker_note"]}</p>')  # trusted HTML with source links
    return "".join(out)


def page(*, title, description, path, root, body, og_type="website"):
    """path: site-relative URL path of this page; root: relative prefix back to the site root."""
    url = SITE + path
    def cur(p):
        return ' aria-current="page"' if path == p else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="{root}feed.xml">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
{FONT}
<link rel="stylesheet" href="{root}assets/site.css">
</head>
<body>
<header class="band"><div class="wrap nav">
<a class="logo" href="{root or './'}">SnackOn<span>Stocks</span></a>
<nav aria-label="Site"><a href="{root or './'}"{cur('/')}>Latest</a><a href="{root}blog/"{cur('/blog/')}>Archive</a><a href="{root}feed.xml">RSS</a></nav>
</div></header>
<main class="band"><div class="wrap">
{body}
</div></main>
<footer class="band"><div class="wrap foot">
<p>{NAME} is published daily for information only. Nothing here is investment, tax or legal advice, or a recommendation to buy or sell any security or digital asset. Figures come from the linked third-party sources and may be delayed or wrong; check them before you act on them.</p>
<p>&copy; {datetime.date.today().year} {NAME} · A <a href="https://serverlessvc.com">Serverless Ventures</a> publication · <a href="{root}feed.xml">RSS</a></p>
</div></footer>
</body>
</html>
"""


def post_list(posts, root):
    return '<ul class="posts">' + "".join(
        f'<li><time datetime="{p["date"]}">{short_date(p["day"])}</time>'
        f'<a href="{root}blog/{p["date"]}/">{esc(p["title"])}</a><p>{esc(p["summary"])}</p></li>'
        for p in posts) + "</ul>"


def build():
    posts = load_posts()
    if not posts:
        sys.exit("no editions in content/")
    latest = posts[0]

    # Home
    inside = "".join(f"<li><b>{esc(t)}</b><span>{esc(d)}</span></li>" for t, d in INSIDE)
    home = f"""{ticker(latest)}
<section class="hero">
<p class="date">Latest edition · {long_date(latest["day"])}</p>
<h1><a href="blog/{latest["date"]}/">{esc(latest["title"])}</a></h1>
<p class="dek">{esc(latest["summary"])}</p>
<a class="btn" href="blog/{latest["date"]}/">Read today's edition</a><a class="btn ghost" href="blog/">All editions</a>
</section>
<section class="sec"><h2>{esc(TAGLINE)}</h2>
<p class="dek" style="margin-bottom:20px">{NAME} is a daily newsletter for people who trade and invest: what moved, why it moved and what is on the calendar next, with every figure linked to its source.</p>
<ul class="inside">{inside}</ul></section>
<section class="sec"><h2>Recent editions</h2>{post_list(posts[:10], "")}
<a class="more" href="blog/">Browse the archive →</a></section>"""
    (ROOT / "index.html").write_text(page(
        title=f"{NAME} — {TAGLINE}", description=DESCRIPTION, path="/", root="", body=home), encoding="utf-8")

    # Archive
    archive = f"""<section class="hero"><p class="date">Archive</p><h1>Every edition</h1>
<p class="dek">{len(posts)} daily edition{"s" if len(posts) != 1 else ""} of stock and crypto coverage, newest first.</p></section>
<section class="sec"><h2>All editions</h2>{post_list(posts, "../")}</section>"""
    (ROOT / "blog").mkdir(exist_ok=True)
    (ROOT / "blog" / "index.html").write_text(page(
        title=f"Archive — {NAME}", description=f"Every daily edition of {NAME}.",
        path="/blog/", root="../", body=archive), encoding="utf-8")

    # Editions
    for n, p in enumerate(posts):
        newer = posts[n - 1] if n > 0 else None
        older = posts[n + 1] if n + 1 < len(posts) else None
        pager = '<nav class="pager" aria-label="Editions">' + (
            f'<a href="../{older["date"]}/">← {short_date(older["day"])}</a>' if older else "<span></span>") + (
            f'<a href="../{newer["date"]}/">{short_date(newer["day"])} →</a>' if newer else "<span></span>") + "</nav>"
        body = f"""{ticker(p)}
<article>
<header class="hero"><p class="date">{long_date(p["day"])}</p><h1>{esc(p["title"])}</h1><p class="dek">{esc(p["summary"])}</p></header>
{p["body"]}
</article>
{pager}"""
        out = ROOT / "blog" / p["date"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(page(
            title=f'{p["title"]} — {NAME}', description=p["summary"],
            path=f'/blog/{p["date"]}/', root="../../", body=body, og_type="article"), encoding="utf-8")

    # 404 (served from any depth, so absolute paths)
    nf = '<section class="hero"><p class="date">404</p><h1>That page isn’t here.</h1><p class="dek">Try the latest edition or the archive.</p><a class="btn" href="/">Latest edition</a><a class="btn ghost" href="/blog/">Archive</a></section>'
    (ROOT / "404.html").write_text(page(
        title=f"Not found — {NAME}", description=DESCRIPTION, path="/404.html", root="/", body=nf), encoding="utf-8")

    # RSS
    def pub(day):
        return email.utils.format_datetime(datetime.datetime(day.year, day.month, day.day, 12, 40, tzinfo=datetime.timezone.utc))
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{SITE}/blog/{p['date']}/</link>"
        f"<guid>{SITE}/blog/{p['date']}/</guid><pubDate>{pub(p['day'])}</pubDate>"
        f"<description>{esc(p['summary'])}</description></item>\n" for p in posts[:30])
    (ROOT / "feed.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
        f"<title>{NAME}</title><link>{SITE}/</link><description>{esc(DESCRIPTION)}</description><language>en-us</language>\n"
        f'<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>\n{items}</channel></rss>\n', encoding="utf-8")

    # Sitemap
    urls = [f"{SITE}/", f"{SITE}/blog/"] + [f"{SITE}/blog/{p['date']}/" for p in posts]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    print(f"built {len(posts)} edition(s); latest {latest['date']}")


if __name__ == "__main__":
    build()

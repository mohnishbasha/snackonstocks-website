#!/usr/bin/env python3
"""Build the SnackOnStocks static site.

Reads every edition in content/ (YYYY-MM-DD.json metadata + YYYY-MM-DD.html body
fragment) plus content/earnings.json (the current week's earnings calendar) and
writes index.html, blog/, earnings/, signals/, feed.xml, sitemap.xml and 404.html at the repo root. Standard library only.

Usage: python3 scripts/build.py
"""
import datetime
import email.utils
import hashlib
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
SITE = (ROOT / "CNAME").read_text(encoding="utf-8").strip() if (ROOT / "CNAME").exists() else "www.snackonstocks.com"
SITE = "https://" + SITE  # canonical host follows the GitHub Pages custom domain
NAME = "SnackOnStocks"
TAGLINE = "The daily stock and crypto briefing"
DESCRIPTION = ("A daily newsletter on stocks and crypto: the market close, top gainers and losers, "
               "economic data, forex, metals, earnings calls and the geopolitics moving prices.")
FONT = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">')
INSIDE = [
    ("Markets", "The index closes, VIX, yields, oil, gold and Fed odds, plus bitcoin, ether and ETF flows."),
    ("Gainers & losers", "Top five S&P 500 movers each session, and the crypto top 50 over 24 hours and 7 days."),
    ("Economic data", "Releases against consensus, the week's calendar, and central banks at home and abroad."),
    ("Forex & metals", "The dollar and major pairs, gold, silver, copper and the rare-earth supply chain."),
    ("Earnings calls", "The quotes, figures and guidance worth knowing from the latest reports."),
    ("Geopolitics", "The world developments of the last 24 hours that matter for markets."),
]

LEGAL = [  # slug, title, one-line description; body in content/pages/<slug>.html
    ("disclaimer", "Disclaimer", "SnackOnStocks is information only and is not investment advice."),
    ("terms", "Terms of Service", "The terms that cover your use of snackonstocks.com."),
    ("privacy", "Privacy Policy", "What information is handled when you visit snackonstocks.com."),
    ("acceptable-use", "Acceptable Use Policy", "What you may and may not do with snackonstocks.com."),
]
LEGAL_UPDATED = "December 13, 2026"

OWNER = "Serverless Ventures LLC"  # the legal entity that owns the copyright, not the domain or brand
FIRST_YEAR = 2026  # year of first publication
_this_year = datetime.date.today().year
COPYRIGHT_YEARS = str(FIRST_YEAR) if _this_year <= FIRST_YEAR else f"{FIRST_YEAR}–{_this_year}"

GTM_ID = "GTM-NVWZ3HJR"  # Google Tag Manager container; set to "" to switch tagging off
GTM_HEAD = ("<!-- Google Tag Manager -->\n<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':"
            "new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],"
            "j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src="
            "'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);"
            "})(window,document,'script','dataLayer','" + GTM_ID + "');</script>\n<!-- End Google Tag Manager -->\n") if GTM_ID else ""
GTM_BODY = ('<!-- Google Tag Manager (noscript) -->\n<noscript><iframe src="https://www.googletagmanager.com/ns.html?id=' + GTM_ID +
            '" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>\n') if GTM_ID else ""

esc = html.escape
# Short content hash so browsers and the CDN never pair new pages with an old cached stylesheet.
CSS_VERSION = hashlib.sha256((ROOT / "assets" / "site.css").read_bytes()).hexdigest()[:10]
JS_VERSION = hashlib.sha256((ROOT / "assets" / "mode.js").read_bytes() + (ROOT / "assets" / "scene3d.js").read_bytes()).hexdigest()[:10]
LATEST = ""  # date of the newest edition, set in build()


def load_posts():
    posts = []
    for meta_path in sorted(CONTENT.glob("[0-9]*.json"), reverse=True):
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


def load_earnings():
    path = CONTENT / "earnings.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    for day in data["days"]:
        day["day"] = datetime.date.fromisoformat(day["date"])
    data["start"] = datetime.date.fromisoformat(data["week_of"])
    data["end"] = data["days"][-1]["day"]
    return data


def week_label(e):
    s, t = e["start"], e["end"]
    return f"{s.strftime('%B')} {s.day} to {t.strftime('%B') + ' ' if t.month != s.month else ''}{t.day}, {t.year}"


def earnings_tables(e):
    out = []
    for day in e["days"]:
        rows = "".join(
            f'<tr><td>{esc(r["ticker"])}</td><td>{esc(r["name"])}'
            + (f'<span class="cal-note">{esc(r["note"])}</span>' if r.get("note") else "")
            + f'</td><td>{esc(r.get("when") or "—")}</td><td class="opt">{esc(r.get("call") or "—")}</td>'
            f'<td class="opt">{esc(r.get("period") or "—")}</td><td class="num">{esc(r.get("eps") or "—")}</td></tr>'
            for r in day["reports"])
        d = day["day"]
        out.append(
            f'<section class="sec cal"><h2>{d.strftime("%A")} · {d.strftime("%B")} {d.day}</h2>'
            '<div class="cal-scroll"><table><thead><tr><th>Ticker</th><th>Company</th><th>When</th>'
            '<th class="opt">Call (ET)</th><th class="opt">Period</th><th class="num">EPS est.</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div></section>')
    return "".join(out)


def earnings_teaser(e):
    days = "".join(
        f'<li><b>{d["day"].strftime("%a")} {d["day"].day}</b><span>{esc(" · ".join(r["ticker"] for r in d["reports"]))}</span></li>'
        for d in e["days"])
    return (f'<section class="sec"><h2>Earnings this week</h2><ul class="wk">{days}</ul>'
            '<a class="more" href="earnings/">Full earnings calendar →</a></section>')


def page(*, title, description, path, root, body, og_type="website"):
    """path: site-relative URL path of this page; root: relative prefix back to the site root."""
    url = SITE + path
    def cur(p):
        return ' aria-current="page"' if path == p else ""
    home = root or "./"
    latest_path = f"/blog/{LATEST}/"
    links = (f'<a href="{home}"{cur("/")}>Home</a>'
             f'<a href="{root}blog/{LATEST}/"{cur(latest_path)}>Latest edition</a>'
             f'<a href="{root}earnings/"{cur("/earnings/")}>Earnings</a>'
             f'<a href="{root}signals/"{cur("/signals/")}>Signals</a>'
             f'<a href="{root}blog/"{cur("/blog/")}>Archive</a>'
             f'<a href="{root}feed.xml">RSS</a>'
             f'<a class="cta" href="{root}blog/{LATEST}/">Read today\'s edition</a>')
    legal = " · ".join(f'<a href="{root}{slug}/">{esc(t)}</a>' for slug, t, _ in LEGAL)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
{GTM_HEAD}<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="{root}feed.xml">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="alternate icon" href="{root}favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png">
<meta name="theme-color" content="#0C1D15" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#F3F0E6" media="(prefers-color-scheme: light)">
<meta property="og:image" content="{SITE}/assets/og-image.png">
{FONT}
<link rel="stylesheet" href="{root}assets/site.css?v={CSS_VERSION}">
</head>
<body>
{GTM_BODY}<a class="skip" href="#main">Skip to content</a>
<header class="site-head"><div class="inner">
<a class="logo" href="{home}" aria-label="{NAME} home"><img src="{root}assets/logos/logo-glass.svg" alt="" width="48" height="48"><span>snackonstocks<b>.com</b></span></a>
<nav class="links" aria-label="Main navigation">{links}</nav>
<div class="mode" role="group" aria-label="Display mode"><button type="button" data-mode="2d" aria-pressed="true">2D</button><button type="button" data-mode="3d" aria-pressed="false">3D</button></div>
<button class="menu-btn" id="menu-btn" aria-label="Toggle menu" aria-expanded="false" aria-controls="mobile-menu"><svg width="24" height="24" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/></svg></button>
</div>
<nav class="mobile" id="mobile-menu" aria-label="Mobile navigation">{links}</nav>
</header>
<script>(function(){{var b=document.getElementById("menu-btn"),m=document.getElementById("mobile-menu");b.addEventListener("click",function(){{var o=m.classList.toggle("open");b.setAttribute("aria-expanded",o)}})}})();</script>
<main class="band" id="main"><div class="wrap">
{body}
</div></main>
<footer class="band"><div class="wrap foot">
<p>{NAME} is published daily for information only. Nothing here is investment, tax or legal advice, or a recommendation to buy or sell any security or digital asset. Figures come from the linked third-party sources and may be delayed or wrong; check them before you act on them. See the full <a href="{root}disclaimer/">disclaimer</a>.</p>
<p class="legal">{legal}</p>
<p>&copy; {COPYRIGHT_YEARS} {OWNER}. All rights reserved. {NAME} is a publication of <a href="https://serverlessvc.com">{OWNER}</a>. · <a href="{root}feed.xml">RSS</a></p>
</div></footer>
<script src="{root}assets/mode.js?v={JS_VERSION}-{LATEST}" defer></script>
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
    global LATEST
    LATEST = latest["date"]
    earnings = load_earnings()

    # Data for the 3D market map: the latest edition's ticker
    (ROOT / "assets" / "market.json").write_text(json.dumps({
        "date": latest["date"], "label": short_date(latest["day"]),
        "rows": latest.get("ticker") or [],
    }, ensure_ascii=False) + "\n", encoding="utf-8")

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
{earnings_teaser(earnings) if earnings else ""}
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

    # Earnings calendar
    extra = [f"{SITE}/signals/"]
    if earnings:
        updated = datetime.date.fromisoformat(earnings["updated"])
        body = f"""<section class="hero"><p class="date">Earnings calendar · Week of {week_label(earnings)}</p>
<h1>Who reports this week</h1><p class="dek">{esc(earnings["summary"])}</p></section>
{earnings_tables(earnings)}
<p class="cap" style="padding:0 4px">{earnings["notes_html"]} Updated {short_date(updated)}.</p>"""
        (ROOT / "earnings").mkdir(exist_ok=True)
        (ROOT / "earnings" / "index.html").write_text(page(
            title=f"Earnings calendar: week of {week_label(earnings)} — {NAME}",
            description=earnings["summary"], path="/earnings/", root="../", body=body), encoding="utf-8")
        extra.append(f"{SITE}/earnings/")

    # Legal pages
    for slug, title, desc in LEGAL:
        text = (CONTENT / "pages" / f"{slug}.html").read_text(encoding="utf-8")
        body = (f'<section class="hero"><p class="date">Last updated {LEGAL_UPDATED}</p><h1>{esc(title)}</h1>'
                f'<p class="dek">{esc(desc)}</p></section><section class="sec prose">{text}</section>')
        (ROOT / slug).mkdir(exist_ok=True)
        (ROOT / slug / "index.html").write_text(page(
            title=f"{title} — {NAME}", description=desc, path=f"/{slug}/", root="../", body=body), encoding="utf-8")
        extra.append(f"{SITE}/{slug}/")

    # Signals (placeholder)
    soon = f"""<section class="hero"><p class="date">Signals</p><h1>Coming soon</h1>
<p class="dek">Signals is in the works. Until it launches, the daily edition has what moved and why.</p>
<a class="btn" href="../blog/{latest["date"]}/">Read today's edition</a><a class="btn ghost" href="../feed.xml">Follow by RSS</a></section>"""
    (ROOT / "signals").mkdir(exist_ok=True)
    (ROOT / "signals" / "index.html").write_text(page(
        title=f"Signals: coming soon — {NAME}", description=f"Signals from {NAME} is coming soon.",
        path="/signals/", root="../", body=soon), encoding="utf-8")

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
    urls = [f"{SITE}/", f"{SITE}/blog/"] + extra + [f"{SITE}/blog/{p['date']}/" for p in posts]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    print(f"built {len(posts)} edition(s); latest {latest['date']}")


if __name__ == "__main__":
    build()

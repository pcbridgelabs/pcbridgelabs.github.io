"""Build with Python 3.9+. Native GitHub Pages, no external dependencies."""
import json
import re
import sys
from html import escape as esc
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://pcbridgelabs.github.io/'
PLAY = 'https://play.google.com/store/apps/details?id='
EMAIL = 'pcbridgelabs@gmail.com'
TAGS = 'en ru uk fr es de pt it pl tr zh-Hans zh-Hant ja ko hi ar id vi th nl'.split()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate key: ' + key)
        result[key] = value
    return result


def read(path):
    return json.loads((ROOT / path).read_text('utf8'), object_pairs_hook=unique)


def text(value, limit):
    require(isinstance(value, str) and value.strip() and
            len(value.encode('utf-16-le')) <= limit * 2 and
            not re.search(r'[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]', value),
            'Invalid text: ' + repr(value))


def translations(values):
    require(set(values) == set(TAGS), 'Incomplete translation set')
    for value in values.values():
        text(value, 300)


def validate(data, ui):
    require(data['schemaVersion'] == 2 and len(data['apps']) <= 12, 'Invalid catalog')
    require(set(ui) == set(TAGS), 'Missing site locale')
    for row in ui.values():
        require(set(row) == set(ui['en']), 'Missing UI text')
        for value in row.values():
            text(value, 300)
    for stage in ('development', 'testing', 'available'):
        translations(data['labels'][stage])
    ids, packages, legacy = set(), set(), []
    for app in data['apps']:
        slug = app['id']
        require(re.fullmatch('[a-z][a-z0-9-]{0,47}', slug) and slug not in ids, slug)
        ids.add(slug)
        text(app['name'], 55)
        translations(app['descriptions'])
        require(app['stage'] in ('testing', 'development'), slug)
        icon = app['icon']
        require(re.fullmatch(r'(?:assets/)?[A-Za-z0-9 _-]{1,90}\.webp', icon), icon)
        raw = (ROOT / icon).read_bytes()
        require(len(raw) <= 524288 and raw[:4] == b'RIFF' and raw[8:12] == b'WEBP', icon)
        link = app['playUrl']
        pkg = app.get('packageName')
        if link is not None:
            require(link.startswith(PLAY), slug)
            if pkg is None:
                pkg = link[len(PLAY):]
            require(link == PLAY + pkg, slug)
        if pkg is not None:
            require(len(pkg) <= 150 and re.fullmatch(r'com\.pcbridgelabs(?:\.[a-z][a-z0-9_]*)+', pkg)
                    and pkg not in packages, slug)
            packages.add(pkg)
        if slug == 'pc-keyboard':
            require(pkg == 'com.pcbridgelabs.keyboard', slug)
        if link:
            legacy.append(dict(packageName=pkg, name=app['name'], descriptions=app['descriptions']))
    return dict(schemaVersion=1, apps=legacy)


def page(data, ui, tag, root=False):
    prefix = './' if root else '../'
    direction = 'rtl' if tag == 'ar' else 'ltr'
    t = {k: esc(v) for k, v in ui[tag].items()}
    alternates = '\n'.join(f'<link rel="alternate" hreflang="{k}" href="{URL}{k}/">' for k in TAGS)
    options = '\n'.join(f'<option lang="{k}" dir="auto" value="{k}"{" selected" if tag == k else ""}>{esc(ui[k]["name"])}</option>' for k in TAGS)
    cards = []
    for app in data['apps']:
        slug = app['id']
        link = app['playUrl']
        stage = 'available' if link else app['stage']
        actions = []
        if link:
            actions.append(f'<a dir="ltr" href="{esc(link)}">Google Play ↗</a>')
        if slug == 'pc-keyboard':
            for key in ('privacy', 'terms'):
                suffix = '' if tag == 'en' else ' (EN)'
                actions.append(f'<a hreflang="en" href="{prefix}{key}.html">{t[key]}{suffix}</a>')
        elif not link:
            actions.append(f'<a href="mailto:{EMAIL}?subject={quote(app["name"], safe="")}">{t["contact"]}</a>')
        cards.append(f"""<article class="panel app" id="{slug}">
  <div class="app-header">
    <img class="app-icon" src="{prefix}{quote(app['icon'])}" width="96" height="96" alt="">
    <span class="status">{esc(data['labels'][stage][tag])}</span>
  </div>
  <h2><bdi dir="ltr">{esc(app['name'])}</bdi></h2>
  <p>{esc(app['descriptions'][tag])}</p>
  <div class="actions">{' '.join(actions)}</div>
</article>""")
    articles = '\n'.join(cards)
    return f"""<!doctype html>
<html lang="{tag}" dir="{direction}" data-root="{prefix}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<title>{t['apps']} · {t['support']} | PC Bridge Labs</title>
<meta name="description" content="{t['hero']} · PC Bridge Labs">
<link rel="canonical" href="{URL}{tag}/">
<link rel="alternate" hreflang="x-default" href="{URL}">
{alternates}
<link rel="icon" type="image/jpeg" href="{prefix}assets/pc-bridge-labs.jpeg">
<link rel="stylesheet" href="{prefix}style.css?v=3">
<script defer src="{prefix}language.js"></script>
</head>
<body>
<header class="site-header">
  <a class="brand" href="index.html"><img src="{prefix}assets/pc-bridge-labs.jpeg" width="48" height="48" alt=""><span>PC Bridge Labs</span></a>
  <nav><a href="#apps" aria-current="page">{t['apps']}</a><a href="#support">{t['support']}</a></nav>
  <label class="locale">{t['language']}<select id="language">
{options}
  </select></label>
</header>
<main class="home">
  <section class="hero"><h1>{t['hero']}</h1></section>
  <section id="apps" class="apps" aria-label="{t['apps']}">
{articles}
  </section>
  <section id="support" class="support">
    <h2 class="section-title">{t['support']}</h2>
    <div class="panel">
      <p>{t['email']} <a dir="ltr" href="mailto:{EMAIL}">{EMAIL}</a></p>
      <p class="muted">{t['hint']}</p>
    </div>
  </section>
</main>
<footer class="site-footer">© 2026 PC Bridge Labs · <a href="mailto:{EMAIL}">{t['contact']}</a></footer>
</body>
</html>
"""


def build(check=False):
    data, ui = read('catalog-v2.json'), read('_tools/ui.json')
    require((ROOT / 'catalog-v2.json').stat().st_size <= 65536, 'Catalog exceeds Android limit')
    old = validate(data, ui)
    out = {'index.html': page(data, ui, 'en', True),
           'apps.json': json.dumps(old, ensure_ascii=False, indent=2) + '\n'}
    out.update({tag + '/index.html': page(data, ui, tag) for tag in TAGS})
    for name, content in out.items():
        path = ROOT / name
        if check:
            require(path.read_bytes() == content.encode(), 'Stale output: ' + name)
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(content.encode())


if __name__ == '__main__':
    build('--check' in sys.argv)

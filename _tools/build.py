"""Build with Python 3.9+. Native GitHub Pages, no external dependencies."""
import hashlib
import json
import os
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


def asset(path):
    """Address of a file with its own fingerprint: a replaced file is loaded again at once, an old one stays cached."""
    raw = (ROOT / path).read_bytes()
    if not path.endswith(('.webp', '.jpeg')):
        raw = raw.replace(b'\r\n', b'\n')
    return quote(path) + '?v=' + hashlib.sha256(raw).hexdigest()[:8]


def webp_size(raw):
    """Width and height; the app refuses a logo above 1024 and shows a stand-in, so the build must notice first."""
    if len(raw) < 30 or raw[:4] != b'RIFF' or raw[8:12] != b'WEBP' or int.from_bytes(raw[4:8], 'little') + 8 > len(raw):
        return None
    kind = raw[12:16]
    if kind == b'VP8X':
        return int.from_bytes(raw[24:27], 'little') + 1, int.from_bytes(raw[27:30], 'little') + 1
    if kind == b'VP8L':
        bits = int.from_bytes(raw[21:25], 'little')
        return (bits & 0x3fff) + 1, (bits >> 14 & 0x3fff) + 1
    if kind == b'VP8 ':
        return int.from_bytes(raw[26:28], 'little') & 0x3fff, int.from_bytes(raw[28:30], 'little') & 0x3fff
    return None


def translations(values, what):
    missing, unknown = [t for t in TAGS if t not in values], sorted(set(values) - set(TAGS))
    require(not missing and not unknown, f'{what}: missing languages {missing}, unknown languages {unknown}')
    for value in values.values():
        text(value, 300)


def validate(data, ui):
    require(type(data['schemaVersion']) is int and data['schemaVersion'] == 2, 'schemaVersion must stay 2')
    require(len(data['apps']) <= 12, 'More than 12 apps')
    require(set(ui) == set(TAGS), 'Missing site locale')
    for row in ui.values():
        require(set(row) == set(ui['en']), 'Missing UI text')
        for value in row.values():
            text(value, 300)
    for stage in ('development', 'testing', 'available'):
        translations(data['labels'][stage], 'labels ' + stage)
    ids, packages, legacy = set(), set(), []
    for app in data['apps']:
        lost = [k for k in ('id', 'name', 'icon', 'stage', 'playUrl', 'descriptions') if k not in app]
        require(not lost, f'{app.get("id")}: missing fields {lost}')
        slug = app['id']
        require(re.fullmatch('[a-z][a-z0-9-]{0,47}', slug) and slug not in ids, f'{slug}: wrong or repeated id')
        ids.add(slug)
        text(app['name'], 55)
        translations(app['descriptions'], slug)
        require(app['stage'] in ('testing', 'development'), slug + ': stage must be development or testing')
        icon = app['icon']
        require(re.fullmatch(r'(?:assets/)?[A-Za-z0-9 _-]{1,90}\.webp', icon), f'{slug}: wrong logo path: {icon}')
        # GitHub Pages is case-sensitive, Windows is not.
        path = ROOT / icon
        require(path.is_file() and path.name in os.listdir(path.parent),
                f'{slug}: no such file, check capital letters: {icon}')
        raw = path.read_bytes()
        require(len(raw) <= 524288, icon + ': larger than 512 KiB')
        size = webp_size(raw)
        require(size and 0 < min(size) and max(size) <= 1024, f'{icon}: not a WebP up to 1024 x 1024: {size}')
        link = app['playUrl']
        pkg = app.get('packageName')
        if link is not None:
            require(isinstance(link, str) and link.startswith(PLAY), f'{slug}: playUrl must start with {PLAY}')
            if pkg is None:
                pkg = link[len(PLAY):]
            require(link == PLAY + pkg, slug + ': playUrl does not match packageName')
        if pkg is not None:
            require(len(pkg) <= 150 and re.fullmatch(r'com\.pcbridgelabs(?:\.[a-z][a-z0-9_]*)+', pkg)
                    and pkg not in packages, f'{slug}: package {pkg} is repeated or not com.pcbridgelabs.*')
            packages.add(pkg)
        if slug == 'pc-keyboard':
            require(pkg == 'com.pcbridgelabs.keyboard', slug + ': packageName must stay com.pcbridgelabs.keyboard')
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
        if slug == 'pc-display':
            suffix = '' if tag == 'en' else ' (EN)'
            actions.append(f'<a hreflang="en" href="{prefix}pc-display-privacy.html">{t["privacy"]}{suffix}</a>')
        if slug != 'pc-keyboard' and not link:
            actions.append(f'<a href="mailto:{EMAIL}?subject={quote(app["name"], safe="")}">{t["contact"]}</a>')
        cards.append(f"""<article class="panel app" id="{slug}">
  <div class="app-header">
    <img class="app-icon" src="{prefix}{asset(app['icon'])}" width="96" height="96" alt="">
    <span class="status">{esc(data['labels'][stage][tag])}</span>
  </div>
  <h2><bdi dir="ltr">{esc(app['name'])}</bdi></h2>
  <p>{esc(app['descriptions'][tag])}</p>
  <div class="actions">{' '.join(actions)}</div>
</article>""")
    articles = '\n'.join(cards)
    # The list needs JavaScript; without it plain links lead to every language.
    current = ' aria-current="page"'
    links = '\n'.join(f'<a lang="{k}" hreflang="{k}" href="{prefix}{k}/"{current if tag == k else ""}>{esc(ui[k]["name"])}</a>'
                      for k in TAGS)
    names = esc(', '.join(app['name'] for app in data['apps']))
    # The root chooses a language, so it is x-default with an address of its own, not a copy of /en/.
    address = URL if root else f'{URL}{tag}/'
    return f"""<!doctype html>
<html lang="{tag}" dir="{direction}" data-root="{prefix}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<title>{t['apps']} · {t['support']} | PC Bridge Labs</title>
<meta name="description" content="{t['hero']}: {names}">
<link rel="canonical" href="{address}">
<link rel="alternate" hreflang="x-default" href="{URL}">
{alternates}
<link rel="icon" type="image/jpeg" href="{prefix}assets/pc-bridge-labs.jpeg">
<link rel="stylesheet" href="{prefix}{asset('style.css')}">
<script defer src="{prefix}{asset('language.js')}"></script>
<noscript><style>.locale {{ display: none; }}</style></noscript>
</head>
<body>
<header class="site-header">
  <a class="brand" href="index.html"><img src="{prefix}assets/pc-bridge-labs.jpeg" width="48" height="48" alt=""><span>PC Bridge Labs</span></a>
  <nav><a href="#apps" aria-current="page">{t['apps']}</a><a href="#support">{t['support']}</a></nav>
  <label class="locale">{t['language']}<select id="language">
{options}
  </select></label>
  <noscript><div class="languages">
{links}
  </div></noscript>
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


def sitemap():
    """All addresses with their translations. Legal pages exist only in English."""
    alternates = ''.join(f'<xhtml:link rel="alternate" hreflang="{k}" href="{URL}{k}/"/>' for k in TAGS)
    alternates += f'<xhtml:link rel="alternate" hreflang="x-default" href="{URL}"/>'
    rows = [f'<url><loc>{URL}{path}</loc>{alternates}</url>' for path in [''] + [k + '/' for k in TAGS]]
    rows += [f'<url><loc>{URL}{path}</loc></url>' for path in ('privacy.html', 'terms.html', 'pc-display-privacy.html')]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + '\n'.join(rows) + '\n</urlset>\n')


def build(check=False):
    data, ui = read('catalog-v2.json'), read('_tools/ui.json')
    require((ROOT / 'catalog-v2.json').stat().st_size <= 65536, 'catalog-v2.json is larger than the 64 KiB the app reads')
    old = validate(data, ui)
    out = {'index.html': page(data, ui, 'en', True), 'sitemap.xml': sitemap(),
           'apps.json': json.dumps(old, ensure_ascii=False, indent=2) + '\n'}
    out.update({tag + '/index.html': page(data, ui, tag) for tag in TAGS})
    for name, content in out.items():
        path = ROOT / name
        if check:
            found = path.read_bytes().replace(b'\r\n', b'\n') if path.is_file() else None
            require(found == content.encode(), 'Stale output, run python _tools/build.py: ' + name)
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(content.encode())


if __name__ == '__main__':
    try:
        build('--check' in sys.argv)
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f'STOPPED, nothing was written. {type(error).__name__}: {error}')
    print('Pages are up to date.' if '--check' in sys.argv else 'Pages are generated.')

"""Look at the site in real browsers: python _tools/browser_test.py [OUT=folder] [SITE=folder] [ENGINE=firefox] [TAGS=en,ar] [JOBS=2] [parts ...]

Needs `pip install playwright pillow` and `playwright install chromium firefox webkit`.
Parts: matrix (Chromium, 20 languages x 9 screens x 2 themes), zoom, others (Firefox, WebKit),
language, keyboard, plain (no JavaScript). Without parts all of them run. Exit code 1 on failures.
Firefox is slow and hungry in the language part: give it a few languages at a time.
Nothing is published: a server on 127.0.0.1 answers like GitHub Pages.
"""
import asyncio
import functools
import http.server
import json
import os
import sys
import threading
import time
from pathlib import Path
from playwright.async_api import async_playwright

ARGS = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
PARTS = [a for a in sys.argv[1:] if '=' not in a] or ['matrix', 'zoom', 'others', 'language', 'keyboard', 'plain']
SITE = Path(ARGS.get('SITE', Path(__file__).resolve().parents[1])).resolve()
OUT = Path(ARGS['OUT']).resolve() if 'OUT' in ARGS else None
UI = json.loads((SITE / '_tools/ui.json').read_text('utf8'))
CATALOG = json.loads((SITE / 'catalog-v2.json').read_text('utf8'))
TAGS = list(UI)
SCREENS = [(320, 568), (360, 800), (412, 915), (800, 360), (768, 1024), (1280, 800), (1366, 768), (1920, 1080), (2560, 1440)]
THEMES = ['dark', 'light']
failures, counts = [], {}


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.webp': 'image/webp',
                      '.html': 'text/html; charset=utf-8', '.ttf': 'font/ttf', '.xml': 'application/xml'}

    protocol_version = 'HTTP/1.1'

    def end_headers(self):
        self.send_header('Cache-Control', 'max-age=600')
        super().end_headers()

    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 256

    def handle_error(self, *a):
        pass  # a page closed before its pictures arrived


def check(part, ok, what):
    counts[part] = counts.get(part, 0) + 1
    if not ok:
        failures.append(f'{part}: {what}')


# Everything a person could see going wrong, measured in the page itself.
MEASURE = r"""() => {
  const bad = [], doc = document.documentElement, W = doc.clientWidth;
  if (doc.scrollWidth > W) bad.push(`page is ${doc.scrollWidth} wide in ${W}`);
  const seen = e => { const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return s.visibility !== 'hidden' && s.display !== 'none' && r.width > 0 && r.height > 0; };
  const name = e => e.tagName.toLowerCase() + (e.className ? '.' + e.className : '') + ' "' + (e.textContent || '').trim().slice(0, 24) + '"';
  const items = [...document.querySelectorAll('.brand, nav a, .locale, h1, h2, .app-icon, .status, .app p, .actions a, .support p, .site-footer, .languages a')].filter(seen);
  for (const e of items) {
    const r = e.getBoundingClientRect();
    if (r.left < -0.5 || r.right > W + 0.5) bad.push('outside the screen: ' + name(e));
    if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline') bad.push('text does not fit: ' + name(e));
  }
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
    const a = items[i], b = items[j];
    if (a.contains(b) || b.contains(a)) continue;
    const p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
    const w = Math.min(p.right, q.right) - Math.max(p.left, q.left), h = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
    if (w > 1 && h > 1) bad.push(`overlap ${Math.round(w)}x${Math.round(h)}: ${name(a)} / ${name(b)}`);
  }
  for (const i of document.querySelectorAll('.app-icon')) {
    const r = i.getBoundingClientRect();
    if (!i.complete || !i.naturalWidth) bad.push('logo not loaded: ' + i.src);
    if (Math.round(r.width) !== 96 || Math.round(r.height) !== 96) bad.push(`logo ${r.width}x${r.height}`);
  }
  for (const a of document.querySelectorAll('.actions a, nav a, .locale select'))
    if (seen(a) && a.getBoundingClientRect().height < 43.5) bad.push('small target: ' + name(a));
  const cards = [...document.querySelectorAll('.app')].map(e => e.getBoundingClientRect());
  if (cards.length > 1 && Math.abs(cards[0].top - cards[1].top) < 1) {
    if (cards.slice(0, 3).some(c => Math.abs(c.height - cards[0].height) > 1)) bad.push('cards in a row differ in height');
  } else if (cards.some(c => Math.abs(c.left - cards[0].left) > 1 || Math.abs(c.width - cards[0].width) > 1)) bad.push('cards are not aligned');
  const rgb = s => (s.match(/[\d.]+/g) || []).map(Number);
  const lum = c => { const f = c.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const back = e => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.length === 3 || c[3] > 0) return c; } return [255, 255, 255]; };
  let worst = 99;
  for (const e of [...items, ...document.querySelectorAll('.locale select')]) {
    if (e.tagName === 'IMG') continue;
    const s = getComputedStyle(e), a = lum(rgb(s.color)), b = lum(back(e));
    const c = (Math.max(a, b) + .05) / (Math.min(a, b) + .05); worst = Math.min(worst, c);
    if (c < 4.5) bad.push(`contrast ${c.toFixed(2)}: ${name(e)}`);
  }
  if (document.body.innerText.includes('\ufffd')) bad.push('damaged characters');
  return {bad, worst, lang: doc.lang, dir: doc.dir, bg: getComputedStyle(document.body).backgroundColor,
    surface: getComputedStyle(document.querySelector('.app')).backgroundColor,
    accent: getComputedStyle(document.querySelector('#pc-keyboard .actions a')).color,
    letter: getComputedStyle(document.querySelector('h1')).letterSpacing};
}"""


def expected_texts(tag):
    ui = UI[tag]
    out = [ui['hero'], ui['apps'], ui['support'], ui['hint'], ui['contact'], ui['privacy'], ui['terms']]
    for app in CATALOG['apps']:
        out += [app['name'], app['descriptions'][tag], CATALOG['labels']['available' if app['playUrl'] else app['stage']][tag]]
    return out


async def visit(page, part, base, tag, theme, size, shot=None):
    where = f'{tag} {size[0]}x{size[1]} {theme}'
    answer = await page.goto(f'{base}/{tag}/')
    await page.evaluate('document.fonts.ready')
    m = await page.evaluate(MEASURE)
    check(part, answer.status == 200 and not m['bad'], f'{where}: {m["bad"][:4]}')
    check(part, (m['lang'], m['dir']) == (tag, 'rtl' if tag == 'ar' else 'ltr'), f'{where}: lang/dir {m["lang"]} {m["dir"]}')
    want = (('rgb(11, 12, 13)', 'rgb(22, 24, 25)', 'rgb(57, 243, 198)') if theme == 'dark'
            else ('rgb(245, 245, 245)', 'rgb(255, 255, 255)', 'rgb(0, 125, 101)'))
    check(part, (m['bg'], m['surface'], m['accent']) == want, f'{where}: colours {m["bg"]} {m["surface"]} {m["accent"]}')
    body = await page.inner_text('body')
    missing = [t for t in expected_texts(tag) if t not in body.replace('\u200b', '')]
    check(part, not missing, f'{where}: missing text {missing[:2]}')
    if shot:
        shot.parent.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=shot, full_page=size[0] < 1000)
    return m['worst']


async def matrix(engine, base, part, tags, screens, themes, scale=1):
    gate = asyncio.Semaphore(6)
    browser = await engine.launch()

    async def one(theme, size):
        async with gate:
            ctx = await browser.new_context(viewport=dict(width=size[0], height=size[1]), color_scheme=theme, device_scale_factor=scale)
            page = await ctx.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('response', lambda r: errors.append(f'{r.status} {r.url}') if r.status >= 400 else None)
            worst = 99
            for tag in tags:
                shot = OUT / part / f'{size[0]}x{size[1]}-{theme}' / f'{tag}.png' if OUT else None
                worst = min(worst, await visit(page, part, base, tag, theme, size, shot))
            check(part, not errors, f'{size} {theme}: {errors[:3]}')
            await ctx.close()
            return worst

    worst = await asyncio.gather(*[one(t, s) for t in themes for s in screens])
    await browser.close()
    print(f'{part}: {len(tags) * len(screens) * len(themes)} pages, lowest contrast {min(worst):.2f}', flush=True)


LISTS = {'zh-TW': 'zh-Hant', 'zh-HK': 'zh-Hant', 'zh-MO': 'zh-Hant', 'zh-CN': 'zh-Hans', 'zh-SG': 'zh-Hans', 'zh': 'zh-Hans',
         'zh-Hant-HK': 'zh-Hant', 'zh-Hans-HK': 'zh-Hans', 'pt-BR': 'pt', 'pt-PT': 'pt', 'id-ID': 'id', 'in': 'id', 'in-ID': 'id',
         'en-GB': 'en', 'sw-KE': 'en', 'sw,uk': 'uk', 'de-AT,en': 'de', '': 'en'}


async def language(engine, name, base):
    """Detection, choice by hand, storage. Every engine."""
    part = 'language-' + name
    browser = await engine.launch()

    async def fresh(langs, blocked=False):
        ctx = await browser.new_context()
        script = f"Object.defineProperty(navigator,'languages',{{get:()=>{json.dumps([x for x in langs.split(',') if x])}}});"
        script += f"Object.defineProperty(navigator,'language',{{get:()=>{json.dumps(langs.split(',')[0] or 'xx')}}});"
        if blocked:
            script += "Object.defineProperty(window,'localStorage',{get(){throw new DOMException('denied','SecurityError')}});"
        await ctx.add_init_script(script)
        page = await ctx.new_page()
        page.moves, page.faults = [], []
        page.on('framenavigated', lambda f: page.moves.append(f.url))
        page.on('pageerror', lambda e: page.faults.append(str(e)))
        return ctx, page

    async def lands(page, tag, what):
        await page.wait_for_function('t => document.documentElement.lang === t && document.readyState === "complete"', arg=tag, timeout=8000)
        check(part, await page.input_value('#language') == tag, f'{what}: the list shows {await page.input_value("#language")}')

    async def guarded(coro, what):
        try:
            await coro
        except Exception as e:
            check(part, False, f'{what}: {str(e).splitlines()[0]}')

    async def detect(langs, tag):
        ctx, page = await fresh(langs)
        await page.goto(base + '/?from=test#support')
        await lands(page, tag, 'detect ' + langs)
        await page.wait_for_timeout(120)
        check(part, len(page.moves) == (1 if tag == 'en' else 2), f'{langs}: moves {page.moves}')
        check(part, page.url.endswith('?from=test#support') and not page.faults, f'{langs}: {page.url} {page.faults}')
        await ctx.close()

    async def choose(tag):
        ctx, page = await fresh('de' if tag != 'de' else 'fr')
        await page.goto(base + '/')
        await lands(page, 'de' if tag != 'de' else 'fr', 'start')
        await page.select_option('#language', tag)
        await lands(page, tag, 'choose')
        await page.reload()
        await lands(page, tag, 'reload')
        again = await ctx.new_page()  # opened again later
        await again.goto(base + '/')
        await lands(again, tag, 'open again')
        await again.click('.brand')
        await lands(again, tag, 'logo link')
        other = 'ja' if tag != 'ja' else 'ko'
        await again.goto(f'{base}/{other}/')  # a shared link shows its own language and does not change the choice
        await lands(again, other, 'direct link')
        await again.goto(base + '/')
        await lands(again, tag, 'after a direct link')
        for key in ('privacy', 'terms'):
            await again.goto(f'{base}/{tag}/')
            await again.click(f'a[href$="{key}.html"]')
            await again.wait_for_url(f'**/{key}.html')
            check(part, await again.evaluate('document.documentElement.lang') == 'en', f'{tag} {key}')
            await again.click('.brand')
            await lands(again, tag, f'back from {key}')
        await ctx.close()

    async def no_storage():
        ctx, page = await fresh('uk', blocked=True)
        await page.goto(base + '/')
        await lands(page, 'uk', 'no storage')
        await page.select_option('#language', 'ar')
        await lands(page, 'ar', 'no storage, choice')
        check(part, not page.faults, f'no storage: {page.faults}')
        await page.go_back()
        await lands(page, 'uk', 'back')
        await ctx.close()

    jobs = [guarded(detect(k, v), 'detect ' + k) for k, v in LISTS.items() if 'TAGS' not in ARGS]
    tags = ARGS['TAGS'].split(',') if 'TAGS' in ARGS else TAGS
    jobs += [guarded(detect(t, t), 'detect ' + t) for t in tags]
    jobs += [guarded(choose(t), 'choose ' + t) for t in tags] + [guarded(no_storage(), 'no storage')]
    gate = asyncio.Semaphore(int(ARGS.get('JOBS', 6)))

    async def limited(job):
        async with gate:
            await job
    await asyncio.gather(*map(limited, jobs))
    await browser.close()
    print(part, counts.get(part), 'checks', flush=True)


async def keyboard(engine, base):
    """Tab reaches every control in reading order, the focus is visible, the list answers to keys."""
    browser = await engine.launch()
    for tag in ('en', 'ar', 'ja'):
        for theme in THEMES:
            page = await browser.new_page(color_scheme=theme)
            await page.goto(f'{base}/{tag}/')
            want = await page.evaluate("[...document.querySelectorAll('a[href], select')].filter(e => e.getClientRects().length).length")
            order, visible = [], []
            for _ in range(want):
                await page.keyboard.press('Tab')
                f = await page.evaluate("""() => { const e = document.activeElement, s = getComputedStyle(e);
                    return [[...document.querySelectorAll('a[href], select')].indexOf(e), s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2]; }""")
                order.append(f[0])
                visible.append(f[1])
            check('keyboard', order == sorted(set(order)) and len(order) == want and -1 not in order, f'{tag}: order {order}')
            check('keyboard', all(visible), f'{tag} {theme}: no visible focus {visible}')
            await page.focus('#language')
            await page.keyboard.press('ArrowDown')
            after = TAGS[min(TAGS.index(tag) + 1, len(TAGS) - 1)]
            await page.keyboard.press('Enter')
            await page.wait_for_timeout(400)
            lang = await page.evaluate('document.documentElement.lang')
            check('keyboard', lang in (tag, after), f'{tag}: list by keys opened {lang}')
            await page.close()
    await browser.close()
    print('keyboard', counts.get('keyboard'), 'checks', flush=True)


async def plain(engine, base):
    """Without JavaScript the text is there and every language can be reached."""
    browser = await engine.launch()
    ctx = await browser.new_context(java_script_enabled=False)
    for tag in [''] + TAGS:
        page = await ctx.new_page()
        await page.goto(f'{base}/{tag + "/" if tag else ""}')
        body = await page.inner_text('body')
        missing = [t for t in expected_texts(tag or 'en') if t not in body]
        check('plain', not missing, f'{tag or "root"}: {missing[:2]}')
        links = [await a.get_attribute('hreflang') for a in await page.locator('.languages a').all() if await a.is_visible()]
        check('plain', links == TAGS, f'{tag or "root"}: {len(links)} of {len(TAGS)} language links')
        check('plain', not await page.locator('.locale').is_visible(), f'{tag or "root"}: a language list that does nothing')
        if tag in ('', 'ar') and OUT:
            await page.screenshot(path=OUT / f'no-javascript-{tag or "root"}.png', full_page=True)
        await page.close()
    await browser.close()
    print('plain', counts.get('plain'), 'checks', flush=True)


async def main():
    server = Server(('127.0.0.1', 0), functools.partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}'
    start = time.time()
    if OUT:
        OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        if 'matrix' in PARTS:
            await matrix(p.chromium, base, 'matrix', TAGS, SCREENS, THEMES)
        jobs = []
        if 'zoom' in PARTS:  # 200%: the same window has half the room, drawn twice as large
            jobs.append(matrix(p.chromium, base, 'zoom', TAGS, [(640, 400), (683, 384), (960, 540)], ['dark'], 2))
        if 'others' in PARTS:
            jobs += [matrix(e, base, n, TAGS, [(320, 568), (768, 1024), (1366, 768)], ['light'])
                     for n, e in (('firefox', p.firefox), ('webkit', p.webkit))]
        if 'keyboard' in PARTS:
            jobs.append(keyboard(p.chromium, base))
        if 'plain' in PARTS:
            jobs.append(plain(p.chromium, base))
        await asyncio.gather(*jobs)
        if 'language' in PARTS:
            await asyncio.gather(*[language(e, n, base) for n, e in (('chromium', p.chromium), ('firefox', p.firefox), ('webkit', p.webkit))
                                   if ARGS.get('ENGINE', n) == n])
    server.shutdown()
    for f in failures[:60]:
        print('FAIL', f)
    print(f'{"FAIL" if failures else "PASS"}: {sum(counts.values())} checks, {len(failures)} failures, {time.time() - start:.0f} s')
    sys.exit(bool(failures))


asyncio.run(main())

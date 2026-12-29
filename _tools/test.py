from copy import deepcopy
from html.parser import HTMLParser
from urllib.parse import unquote
from xml.etree import ElementTree
import build as b


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.tags = []
        self.feed(path.read_text("utf8"))

    def handle_starttag(self, name, attrs):
        a = dict(attrs)
        self.tags.append((name, a))
        for key in ('src', 'href'):
            ref = a.get(key, '')
            if ref and not ref.startswith(('#', 'https:', 'mailto:')):
                target = self.path.parent / unquote(ref.split('?')[0])
                assert (target / 'index.html' if ref.endswith('/') else target).is_file(), ref


b.build(True)
data, ui = b.read('catalog-v2.json'), b.read('_tools/ui.json')
for lang in b.TAGS:
    tags = Page(b.ROOT / lang / 'index.html').tags
    for key in ('privacy', 'terms'):
        assert sum(t == 'a' and a.get('href') == f'../pc-display-{key}.html' for t, a in tags) == 1
    assert ('html', dict(lang=lang, dir='rtl' if lang == 'ar' else 'ltr', **{'data-root':'../'})) in tags
    assert [a['value'] for t,a in tags if t=='option'] == b.TAGS
    assert [a['value'] for t,a in tags if t=='option' and 'selected' in a] == [lang]
    assert len([1 for t,a in tags if t=='article']) == len(data['apps'])

# Search engines: an address of its own for every page, the same set of translations everywhere, a complete site map.
canonical = set()
for name in [''] + [lang + '/' for lang in b.TAGS]:
    tags = Page(b.ROOT / name / 'index.html').tags
    canonical |= {a['href'] for t, a in tags if a.get('rel') == 'canonical'}
    assert {(a['hreflang'], a['href']) for t, a in tags if a.get('rel') == 'alternate'} == \
        {(k, f'{b.URL}{k}/') for k in b.TAGS} | {('x-default', b.URL)}
    assert [a['hreflang'] for t, a in tags if t == 'a' and a['href'].endswith('/') and 'hreflang' in a] == b.TAGS
places = {''} | {lang + '/' for lang in b.TAGS}
assert canonical == {b.URL + p for p in places}
site = ElementTree.parse(b.ROOT / 'sitemap.xml').getroot()
space = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
assert {u.find(space + 'loc').text for u in site} == {b.URL + p for p in places | {'privacy.html', 'terms.html', 'pc-display-privacy.html', 'pc-display-terms.html'}}
assert (b.ROOT / 'app-ads.txt').read_text().strip() == 'google.com, pub-9273871700044859, DIRECT, f08c47fec0942fa0'

# Logos the app would refuse must stop the build.
good = (b.ROOT / data['apps'][0]['icon']).read_bytes()
assert b.webp_size(good) == (192, 192)
assert b.webp_size(good[:-9]) is None and b.webp_size(b'GIF89a' + good) is None
wide = b'RIFF' + (22).to_bytes(4, 'little') + b'WEBPVP8X' + bytes([10, 0, 0, 0, 0, 0, 0, 0]) + (1024).to_bytes(3, 'little') + (99).to_bytes(3, 'little')
assert b.webp_size(wide) == (1025, 100)

sample = deepcopy(data)
extra = deepcopy(data['apps'][0])
extra.update(id='test-only', name='Example <&>', stage='development', playUrl=None)
extra.pop('packageName')
sample['apps'].append(extra)
before = b.validate(sample, ui)
assert 'Example &lt;&amp;&gt;' in b.page(sample, ui, 'ru')
extra['playUrl'] = b.PLAY+'com.pcbridgelabs.testonly'
after = b.validate(sample, ui)
assert len(after['apps']) == len(before['apps']) + 1
for lang in b.TAGS:
    assert extra['playUrl'] in b.page(sample, ui, lang)
for bad in ['https://example.org', b.PLAY+'com.other.app', extra['playUrl']+'&ref=bad', b.PLAY+'com.pcbridgelabs.keyboard']:
    extra['playUrl'] = bad
    try:
        b.validate(sample, ui)
    except ValueError:
        continue
    raise AssertionError(bad)
for field, value in [('icon', 'assets/PC-keyboard.webp'), ('icon', 'assets/none.webp'), ('stage', 'available'),
                     ('descriptions', {'en': 'Only English'}), ('name', 'x' * 56), ('id', 'pc-display')]:
    broken = deepcopy(data)
    broken['apps'][0][field] = value
    try:
        b.validate(broken, ui)
    except ValueError:
        continue
    raise AssertionError((field, value))
print('20 pages, links, search engine addresses, logos, draft, publication, legacy filtering, invalid entries PASS')

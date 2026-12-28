from copy import deepcopy
from html.parser import HTMLParser
from urllib.parse import unquote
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
                assert (self.path.parent / unquote(ref.split('?')[0])).is_file(), ref


b.build(True)
data, ui = b.read('catalog-v2.json'), b.read('_tools/ui.json')
for lang in b.TAGS:
    tags = Page(b.ROOT / lang / 'index.html').tags
    assert ('html', dict(lang=lang, dir='rtl' if lang == 'ar' else 'ltr', **{'data-root':'../'})) in tags
    assert [a['value'] for t,a in tags if t=='option'] == b.TAGS
    assert [a['value'] for t,a in tags if t=='option' and 'selected' in a] == [lang]
    assert len([1 for t,a in tags if t=='article']) == len(data['apps'])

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
print('20 pages, internal links, draft, publication, legacy filtering, invalid URLs PASS')

# PC Bridge Labs catalog

Edit catalog-v2.json at the site root. Use a stable id, a WebP icon in the root or assets directory (up to 1024 × 1024 and 512 KiB), a brand name, stage (development or testing), descriptions in all 20 locales and playUrl set to null. Never reuse an id. Optional packageName identifies an app before release. PC Keyboard must keep its packageName.

When publicly listed, set playUrl to the canonical https://play.google.com/store/apps/details?id=com.pcbridgelabs.<package> URL without tracking parameters. The URL takes precedence over stage. A supplied packageName must match. To withdraw the link set playUrl to null. Never put a closed test link here.

Run from the repository root before committing the source and generated files together:

    python _tools/build.py
    python -B _tools/test.py
    node _tools/language.test.js

Static pages are generated, not edited independently. UI copy is in _tools/ui.json. The homepage chooses a language locally. A direct locale link always wins. Legal documents retain their original English text.

Old Android builds read apps.json, generated with only public listings. New builds read catalog-v2.json directly. Limit 12 entries and 64 KiB total. Use a new icon filename for immediate invalidation. No deployment workflow or external translation API is required.

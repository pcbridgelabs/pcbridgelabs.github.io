# PC Bridge Labs catalog

`catalog-v2.json` in the site root is the only place that describes the apps. The 20 language pages, the root page, `apps.json` (old Android builds) and `sitemap.xml` are generated from it: never edit them by hand. Instructions for the owner in Russian: `CATALOG-MAINTENANCE-ru.md`.

## An entry

| Field | Rule |
|---|---|
| `id` | stable, lower case, digits and hyphens; never reuse one |
| `name` | brand name, not translated, up to 55 characters |
| `icon` | WebP in the root or in `assets/`, up to 1024 × 1024 and 512 KiB; letters, digits, spaces, `_` and `-` in the name |
| `stage` | `development` or `testing`; ignored while `playUrl` is set |
| `playUrl` | `null`, or exactly `https://play.google.com/store/apps/details?id=com.pcbridgelabs.<package>` once the listing is public. Never a closed test link |
| `packageName` | optional before the release; must match `playUrl`. PC Keyboard must keep its own |
| `descriptions` | all 20 languages, up to 300 characters each |

At most 12 entries and 64 KiB. The application refuses a catalog that breaks a rule and keeps the previous one, so check before the change reaches `main`:

    python _tools/build.py
    python -B _tools/test.py
    node _tools/language.test.js

`build.py` names the entry and the problem and writes nothing when something is wrong.

## What happens on GitHub

`.github/workflows/pages.yml` builds and tests every branch and pull request without writing anything. On the default branch it also commits the generated files and asks GitHub Pages for a build (a push made by a workflow does not start one). Forgetting to run the generator is therefore harmless. If the default branch is protected, allow GitHub Actions to push to it or commit the generated files yourself.

The new Android builds read `catalog-v2.json`, the old ones `apps.json`, which lists only published apps. Addresses of styles, scripts and logos on the pages carry a fingerprint, so browsers load a replaced file at once. Android asks for a logo again after a day, or at once under a new file name.

## Languages

Texts of the pages are in `ui.json`. The root page chooses the language on the device: the saved choice, then the browser languages, then English. A direct link to a language always wins. Without JavaScript the pages show plain links to all languages. The legal pages stay in English.

## Browsers

`python _tools/browser_test.py` checks the layout in Chromium (20 languages, nine screens, two themes, 200% zoom), Firefox and WebKit, language choice, keyboard and the pages without JavaScript. It needs Playwright and runs only on this computer.

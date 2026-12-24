# Business landing page (portfolio demonstration)

A responsive one-page site for **Fernhollow Garden Studio, a fictional business**.
Plain HTML, CSS and JavaScript with no frameworks or external files.

## View it
Double-click `index.html`.

## Contact form
It checks the fields and shows a success message. It does **not** send or store anything,
so it cannot be used to receive enquiries. A real site would need a form service or server,
a privacy notice, and changes to the security rule at the top of `index.html`.

## Files
| File | Contents |
|---|---|
| `index.html`, `styles.css`, `script.js` | The website |
| `screenshots/` | Desktop and mobile layouts |
| `tests/` | Browser test and its latest output |

## Test
`python tests/test_site.py` (needs `pip install playwright` then `playwright install chromium`).
It was run in Chromium only, at 1280, 390 and 320 pixels wide. Not tested in Safari,
Firefox or on a physical phone.

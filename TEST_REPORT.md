# Taskboard test report

## Scope and environment

Tested the locally developed assessment implementation using synthetic data only, Python 3.12 and Flask 3.1.3. Automated API tests use Flask's test client with a fresh SQLite database for each test. No assessment portal or personal data was accessed.

## Automated results

**26 tests passed, 0 failed (Python unittest).** JavaScript syntax check passed using `node --check static/app.js`.

| Test | Reproduction / expected result | Actual |
|---|---|---|
| Dashboard route | GET / returns HTML with Taskboard | Pass |
| Create and retrieve | POST title, expect 201 and Location; GET Location returns same task | Pass |
| Missing title | POST {} → 400, no task added | Pass |
| Invalid titles | POST empty, whitespace, wrong types, overlong, NUL or lone surrogate title → 400 | Pass |
| Title boundary | 200-char title accepted; surrounding whitespace trimmed | Pass |
| Unicode | Create Telugu and emoji title, preserve value | Pass |
| Extra fields | Supply id or status on create → 400 | Pass |
| Malformed JSON | POST invalid JSON with JSON content type → 400 | Pass |
| Non-object body | POST array, null, number or string → 400 | Pass |
| Content type | POST form/plain data → 415 | Pass |
| Request size | POST body over 64 KiB → 413 | Pass |
| Empty list | GET /tasks → 200 with [] | Pass |
| Multiple tasks | Create twice and list → ID order | Pass |
| Duplicate titles | Create same title twice → distinct IDs | Pass |
| Status update | PATCH each supported status, repeat same status → 200 and correct value | Pass |
| Invalid status | PATCH invalid status/type or extra fields → 400, original unchanged | Pass |
| Invalid PATCH body | Malformed body → 400, wrong content type → 415 | Pass |
| Status filtering | Filter pending/completed; invalid filter → 400 | Pass |
| Missing ID | GET/PATCH/DELETE nonexistent ID → 404 | Pass |
| Invalid ID | GET/PATCH/DELETE zero, negative, text, decimal or too-large ID → 404 | Pass |
| Delete | DELETE existing task → 204 with empty body, subsequent GET → 404 | Pass |
| Repeat delete / ID | Delete twice → 204 then 404; next created task gets new ID | Pass |
| Persistence | Open new app instance with same database → status saved | Pass |
| SQL-like title | Store SQL-looking text literally, tasks table remains available | Pass |
| HTML-like title | Store literal HTML-like string in API JSON | Pass |
| Unsupported method | PUT /tasks → 405 with Allow header and JSON error | Pass |

## Browser checks

An optional Playwright smoke test is included to reproduce create/list/update/filter/search/delete, reload persistence, mobile-width layout and JavaScript runtime checks. The available Chromium launcher failed because the browser executable was not installed; therefore the full visual/browser workflow remains **not verified**. The dashboard HTML endpoint and JavaScript syntax were verified.

## Defect report

No reproducible API implementation defect was found in the 26 executed checks. This is not a claim that the entire application is defect-free. Browser interactions and the external assessment portal have not been independently verified. The Chromium launch problem is an environment limitation, not a reproduced application defect.

Portal defects, if personally reproduced, should be recorded separately:
- Defect ID and short title
- Environment and prerequisites (synthetic data only)
- Exact steps to reproduce
- Expected result
- Actual result and evidence
- Reproducibility, severity and impact

## Reproduction

From the extracted project root, install requirements and run `python -m unittest discover -v`. For a live manual check, start `python app.py` and open http://127.0.0.1:5000/. See README.md for Windows commands.

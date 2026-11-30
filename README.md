# Lead Source Tracker

Prototype for the co-op developer technical assessment. It fixes one broken connection from the funnel diagram: **Website to Contact form**. Every lead is saved with the channel that brought them (Perplexity, ChatGPT, LinkedIn, and so on) and shown on a dashboard.

## What it does

1. A script on the page (`static/tracker.js`) saves where the visitor came from: the `utm_source` tag, else the referrer host, else "direct". It keeps the first source that found them and the most recent real one in a 90 day cookie, but only after the visitor accepts the cookie banner.
2. The contact form also asks "How did you hear about us?" because AI tools often strip the referrer.
3. The FastAPI server (`app.py`) cleans both answers (`db.py`) and saves the lead in SQLite. Sources use get or create, so "ChatGPT", "chat gpt" and chatgpt.com all become one `chatgpt` row.
4. The dashboard (`/dashboard`) shows leads per source, recent leads (first touch, last touch, what they said, final source) and data quality numbers: capture rate, direct rate and detection accuracy.

What the person says wins. If they say nothing, the detected source is used.

## Run it

```
pip install fastapi uvicorn python-multipart
uvicorn app:app --reload
```

- Form: http://127.0.0.1:8000/ (try `/?utm_source=perplexity` to simulate a Perplexity click)
- Dashboard: http://127.0.0.1:8000/dashboard

## Tests (golden set)

```
python tests/run_golden.py
```

`tests/golden_set.json` has mock inputs for every case I could think of, with the exact output I expect for each. The script runs them through the real code in a throwaway database and prints PASS or FAIL with expected vs actual. The cookie logic is JavaScript, so those cases run with Node (`tests/touch_runner.js`). Node is optional; without it those cases are skipped.

Covers: every known source, unknown sites, blank and missing values, uppercase, extra spaces, nicknames, long inputs, return visits, coming back from a different source, internal links, duplicate sources, all direct leads and an empty database.

## Files

| File | What it is |
| --- | --- |
| `app.py` | FastAPI routes: form, submit, dashboard, stats API |
| `db.py` | Database, cleaning rules, get or create, quality numbers |
| `static/index.html` | Contact form and cookie banner |
| `static/tracker.js` | Source detection and cookie rules |
| `static/dashboard.html` | Dashboard |
| `tests/` | Golden set and test runners |

## Limits

- Runs on mock data and test links, not the real site.
- A cookie follows one browser, not a person across devices, and Safari can shorten JavaScript cookies. The "how did you hear about us" box covers those gaps.
- Not yet connected to a calendar or CRM, so Meeting booked doesn't keep its source yet.

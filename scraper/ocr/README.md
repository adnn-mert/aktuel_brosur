# OCR step

`python -m scraper ocr --state-dir state --out out` runs in `scrape.yml` between "Scrape" and
"Publish". It reads the page images of new brochures whose chain prints prices only in the
images, with Gemini (`gemini-4-hydrogen`, `thinkingLevel: LOW`, the page prompt in
`gemini._pages_prompt`), and adds the products to `out/`. Code: `pipeline.py` (the step),
`state.py` (what it remembers between runs).

## Model

`gemini.DEFAULT_MODEL` is the only place the model is named; the step (`pipeline.MODEL`) and
`python -m scraper.ocr.evaluate` (default `--model`) both use it. Checked on 2026-12-08 in the
official docs:

| | `gemini-4-hydrogen` (used) | `gemini-4-neon` |
|---|---|---|
| free tier of the Gemini API | yes, "Free of charge" | "not available on the Free tier" |
| image input | yes | yes |
| thinking levels | low, medium, high (default), xhigh; minimal is rejected | low, medium, high, xhigh |
| paid Standard price per 1M tokens (input / output incl. thinking) | $1.50 / $7.50 | $3.00 / $15.00 |

Sources: <https://aistudio.google.com/docs/models/gemini-4-hydrogen>,
<https://aistudio.google.com/docs/models/gemini-4-neon>, <https://aistudio.google.com/docs/pricing>,
<https://aistudio.google.com/docs/whats-new-gemini-4-hydrogen>. The docs publish no free-tier
RPM or RPD for these models (<https://aistudio.google.com/docs/rate-limits> points to the AI
Studio console), so the budget below still assumes about 20 requests a day; check the console
and lower the limits if it shows less. The docs show `thinkingLevel` with `LOW` in the
`ThinkingConfig` reference and Hydrogen with `thinking_level="low"` in the SDK examples; the
REST `generateContent` request with `thinkingConfig.thinkingLevel: LOW` is the same one
`gemini-3.8-flash` was read with.

Changing the model does not re-read anything: a reading is keyed by the page fingerprint and
records the model it was made with (`reading.model`). The evaluator keys its answer cache by
model (and thinking level, media resolution, prompt version), and its report files carry the
model in their name except for `gemini-3.8-flash`, whose earlier reports keep their names.

### Fallback model

`pipeline.FALLBACK_MODEL` (`gemini-3.8-flash`, measured at ~98% with `LOW`) reads with the same
thinking level and prompt when the main model cannot take requests. When a request to the main
model ends busy or unreachable (the "stops" rows below other than 504) or with HTTP 429, the
same request is sent once to the fallback, and every later request of that run goes straight to
the fallback. The log says so, e.g. `gemini-4-hydrogen busy (HTTP 503), retrying with
gemini-3.8-flash`. If the fallback is busy or out of quota too, the run stops as below. Both
requests count against the budget (it counts requests, not models; the free quotas are per
model). `reading.model` names the model that produced the reading; a brochure split over
several requests that changed model on the way records both, `gemini-4-hydrogen+gemini-3.8-flash`.
`FALLBACK_MODEL = None` turns it off; `--no-fallback` does so for one run.

## What it publishes

- `products_ocr/<brochure_id>.json`: the usual product file (`schema/products.schema.json`);
  every product has `"source": "ocr"` and a 0-based `page_index` into the brochure's `pages`.
- `ocr_products_url` on the brochure in `catalog.json`, pointing at that file. `kind`,
  `products_url` and `product_count` are never changed, so app versions that do not know the
  field (v1.0.0, v1.1.x) never show OCR prices without their "broşürden okundu" label.
- `ocr_state.json` (`schema/ocr_state.schema.json`, not read by the app): per brochure the
  page fingerprint that was read, model, thinking level, prompt version and read time, or the
  failed attempts; plus the requests spent on the current quota day.

A reading is dropped (and counts as a failed attempt) when fewer than `max(5, pages)`
products are usable or more products are unusable than usable. A product is unusable without
a name, a price that `prices.parse_ocr_price` understands, or a page. After every change the
whole output is checked with `scraper.core.pipeline.verify_output`; a reading that fails the
check is rolled back, the rest of `out/` is published as the scrape step wrote it.

## Each brochure is read once

The fingerprint is the ordered page list (URL, `w`, `h`) plus the SHA-256 of each page file we
render ourselves (Şok WebP). If it matches the record in the previous output (`state/`, restored
from the `data` branch), the earlier `products_ocr` file is copied over and no request is sent.
New pages mean a new reading. Records of brochures that left the catalog are deleted.

## Budget (free tier: about 20 requests a day, retries included; see "Model")

Constants at the top of `pipeline.py`:

| constant | value | meaning |
|---|---|---|
| `DAILY_REQUEST_LIMIT` | 15 | requests per quota day (America/Los_Angeles calendar day, when Google resets the quota: 10:00 or 11:00 in Turkey) |
| `RUN_REQUEST_LIMIT` | 5 | requests per run (three scheduled runs a day) |
| `MAX_FAILED_ATTEMPTS` | 3 | failed readings of the same pages before a brochure is given up |
| `MAX_PAGES_PER_REQUEST` | 10 | more pages are split into even requests; `page_index` is mapped back |
| `TIME_BUDGET` | 50 min | a brochure is started only if all its requests fit, even at their timeout |

Every request is counted (and saved to `ocr_state.json`) before it is sent. Order: brochures
valid today before upcoming ones, newest start first; expired brochures are never read.

## Errors: whose fault

Nothing is retried with the same model in the same run: a retry would spend a request of the
small daily budget, and the next scheduled run tries again anyway. The only second request is
the one to the fallback model ("Fallback model" above); "stops" below means "stops once the
fallback, if any, has answered the same way".

| answer | counts against the brochure | rest of the run |
|---|---|---|
| HTTP 429 (quota) | no | stops |
| HTTP 500, 502, 503; connection failed or broke (`ConnectError`, `ConnectTimeout`, `PoolTimeout`, `ReadError`, `WriteError`, `CloseError`, `RemoteProtocolError`) | no: the server was busy or unreachable (`GeminiError.transient`) | stops |
| HTTP 504, our read or write timeout | yes: "didn't finish within the deadline" can follow from the request's size, and must not hold the queue forever | goes on |
| other 4xx, unparseable answer, too few or unusable products, output check failure | yes | goes on |

A request that was sent counts against the day's budget whatever the answer. A brochure that
was stopped is not written to `ocr_state.json` at all, so its count stays as it was; with
several requests, the answers already received are dropped and it is read whole next time.

Earlier versions counted busy-server errors as failures. When a record's last error is one
of the busy-server errors above (or the old "server error and no request left to retry it"),
its failed attempts are cleared on load and the run notes it; only the last error is kept,
so the count cannot be trusted. Records given up for other reasons stay given up.

## Running it locally

The key is read only from `GEMINI_API_KEY` (never from a file in this step). Keep the previous
output in its own folder: `scraper run` replaces `--out` and would drop the OCR state.

```bash
python -m scraper run --only sok --state-dir <previous> --out <new>
python -m scraper ocr --state-dir <previous> --out <new> --dry-run
GEMINI_API_KEY="$(cat secrets/gemini_api_key.txt)" python -m scraper ocr --state-dir <previous> --out <new> --max-requests 1
python -m scraper validate <new>/ocr_state.json --type ocr_state
```

`--dry-run` sends nothing, downloads nothing and writes nothing; it lists which brochures are
cached, which would be read and with how many requests.

## Adding a chain

1. Check that its prices really are only in the images (a written list is better: BİM and
   Migros are never on the list) and that its pages are images (`kind` `pages`, no webview).
2. Add the chain id to `OCR_CHAINS` in `pipeline.py` and its printed name to
   `gemini.BROCHURE_STORES` (the prompt says "pages of ONE Turkish supermarket (<name>) brochure").
3. Measure it first with `python -m scraper.ocr.evaluate` if it has any written list to score
   against; otherwise compare a few prices with the pages by hand.
4. Mind the budget: a chain with many or long brochures uses up the 15 daily requests.

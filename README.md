# Çarşı Pazar

> **Türkçe özet:** Çarşı Pazar, Türkiye'deki 14 market zincirinin aktüel broşürlerini bir araya
> getirir. 11 marketin mevcut ürün listelerinde arama yapabilirsiniz. Diğer üçü uygulama içinde
> kendi sitesinde açılır. Gemini'nin görselden okuduğu fiyatlarda “Broşürden okundu” etiketi ve
> ilgili sayfaya bağlantı bulunur. Büyük yazı, yüksek kontrast, iki parmakla veya + / − düğmeleriyle
> yakınlaştırma ve çevrimdışı okuma özellikle yaşlı kullanıcılar düşünülerek tasarlandı.
> GitHub Actions iş akışı broşürleri dört saatte bir toplayacak şekilde ayarlandı. Android APK'ları
> [Releases](https://github.com/adnn-mert/aktuel_brosur/releases/latest) sayfasındadır.
> Çoğu telefon için **arm64**, eski telefonlar için **armv7**, bilgisayardaki emülatör için
> **x86_64** sürümünü seçin. v1.0.0 geçici anahtarla imzalandığından bu sürümü bir kez
> kaldırıp yeniden kurmanız gerekir. Uygulama iPhone'da da denendi. iOS'ta bildirim yoktur.

Çarşı Pazar brings Turkish retailers' promotional brochures ("aktüel broşür") together in a
Flutter app designed for older adults. A GitHub Actions workflow runs on a four-hour schedule
and publishes the catalog, product lists and images to GitHub Pages.

> **About this repository:** the source code of Çarşı Pazar is private. This public
> repository holds this overview, the Android releases, and the data the app reads (the `data`
> branch, served by GitHub Pages). The code can be shown on request, for example in an interview.

<table>
  <tr>
    <td><img src="screenshots/01-ana-ekran.webp" width="200" alt="Home screen with product search, favourites and chain cards"></td>
    <td><img src="screenshots/02-market-ekrani.webp" width="200" alt="Chain screen with current, upcoming and past brochures"></td>
    <td><img src="screenshots/03-goruntuleyici.webp" width="200" alt="Brochure viewer with + / − zoom buttons and page arrows"></td>
    <td><img src="screenshots/04-urun-listesi.webp" width="200" alt="Product list with shelf price and labelled member price"></td>
  </tr>
  <tr>
    <td><img src="screenshots/05-arama-sonuclar.webp" width="200" alt="Search results across chains"></td>
    <td><img src="screenshots/06-bildirim-acik.webp" width="200" alt="New-brochure notifications switched on"></td>
    <td><img src="screenshots/07-sayfa-sec.webp" width="200" alt="Page picker for long catalogues"></td>
    <td><img src="screenshots/08-buyuk-yazi-ana-ekran.webp" width="200" alt="Home screen at 2× font size"></td>
  </tr>
</table>

More screenshots (dark theme, large text, offline and error states) are in
[`screenshots/`](screenshots/).

## Features

- **14 chains.** The scraper collects brochures from 11 chains. A101, CarrefourSA and Gratis
  open in an in-app web view and are excluded from product search.
- **Brochure viewer** for this week, next week and the past four weeks. Pinch, double tap or
  use the + / − buttons to zoom. Large arrows, a "3 / 8" indicator and a page picker help
  readers navigate long catalogues.
- **Product search** covers available lists from all 11 scraped chains. BİM, Migros and Tarım
  Kredi Market publish product cards with prices as text. Gemini reads prices from brochure
  images for Şok, Hakmar, Bizim Toptan, bonVeno, Macrocenter, Metro, Watsons and Rossmann.
  Each price read from an image carries a "Broşürden okundu" label and links to the original page.
- **Offer conditions** appear with the price, including checkout deals ("kasa arkası") and
  minimum spends ("en az X TL alışverişte"). Search lists conditional offers last. Metro prices
  that exclude VAT carry a "KDV hariç" label and a reminder that VAT is added at checkout.
- **Member prices** appear alongside shelf prices when both are available. Card-only offers
  say so explicitly, e.g. "Yalnızca Watsons Club ile".
- **Product photos** open full size with a tap. The calm, high-contrast "Raf Etiketi" design
  puts the price on a shelf ticket at the right of each product card.
- **Favourite chains** on top of the home screen.
- **Offline reading:** brochures and product lists opened once stay readable without internet.
- **New-brochure notifications** on Android per favourite chain (Firebase Cloud Messaging topics), offered
  once after the first favourite and switchable on the home screen.
- Light and dark theme, follows the system font size (layouts tested at 2×), screen-reader
  labels, Turkish UI from a translation file.

Design rules (touch targets ≥ 56 dp, text ≥ 18 sp, one action colour, nothing hidden behind
gestures) are written down in the project's design document.

## Architecture

```mermaid
flowchart LR
    subgraph Actions["GitHub Actions: scrape.yml (every 4 hours)"]
        S["scraper/sources/*<br/>one module per chain"] --> P["pipeline<br/>merge with last good data,<br/>prune, stale"]
        P --> V["validate<br/>(JSON Schema)"]
        V --> O["Optional Gemini OCR<br/>validate and cache results"]
        O --> D[("data branch<br/>single commit")]
        D --> N["notify step"]
    end
    W["chain websites<br/>(HTML, JSON, PDF)"] --> S
    D --> GP["GitHub Pages<br/>catalog.json, products/,<br/>products_ocr/, media/, health.json"]
    GP --> APP["Flutter app<br/>(cache + offline)"]
    N --> FCM["FCM topics<br/>chain-&lt;id&gt;"]
    FCM --> APP
```

- `scraper/` (Python 3.13) collects brochures, converts PDFs to WebP and validates the catalog
  and product lists against the JSON Schemas in `schema/`.
- `scraper/ocr/` runs in GitHub Actions before publication. Only the OCR step receives
  `GEMINI_API_KEY` from GitHub Secrets. It normally reads each brochure once and reuses cached
  results while the page fingerprint stays the same. Without a key, the workflow skips OCR.
- `publish.py` rewrites the `data` branch as a single commit. `notify.py` compares the new catalog
  with the previous one and sends one message per chain with new brochures.
- `app/` (Flutter, Riverpod) reads the catalog and product lists from Pages and caches them
  along with page images. Some images load directly from the chains' sites.

### Robustness

- Every source runs in isolation. If one breaks, its last good data is kept and marked
  `stale`; the others are not affected. An empty result counts as an error, not as "no brochures".
- Output that does not match the schema is not published (the job fails). A source that fails
  three runs in a row gets one `source-failing` issue, which is closed automatically when it
  recovers; the job itself stays green because the other sources were published.
- Brochures more than four weeks past their end date are deleted together with their images on
  every run.
- Notifications never fail the job and stay silent on a chain's first run.

### Scraping policy

- The scraper identifies itself with an honest User-Agent that links to this repository and
  sends at most one request per second per host. A 403 or 429 is reported, not retried.
- No bot-protection bypass: no fake browser fingerprints, proxies, CAPTCHA solving or decoding
  of obfuscated content. A chain that blocks automated access is shown through its own page in
  a web view (A101, CarrefourSA, Gratis) or left out.
- Only the chains' own sites are used; no content from aggregator sites.

### Copyright

Brochure content (images, product names, prices, logos) belongs to the respective chains. This
is a portfolio project, not published on any app store, with no ads and no income. Page images
that the scraper converts from PDFs are deleted four weeks after the brochure ends. If you
represent a chain and want your content removed, please
[open an issue](https://github.com/adnn-mert/aktuel_brosur/issues); the chain will be switched
to a web view or removed.

## Download

Android APKs: [latest release](https://github.com/adnn-mert/aktuel_brosur/releases/latest). Each
release has three files, named `carsi-pazar-<tag>-<abi>.apk`:

| File | For |
| --- | --- |
| `...-arm64.apk` | most phones (recommended) |
| `...-armv7.apk` | older 32-bit phones; try it if arm64 does not install |
| `...-x86_64.apk` | emulators on a PC |

Allow installing from unknown sources when the phone asks. Releases are signed with a permanent
project key (not a store key), so a newer version installs over the previous one and keeps the
favourites. **v1.0.0 was signed with a temporary debug key:** anyone who installed it has to
uninstall it once (favourites are reset) before installing a later version.

## How it was built

A Claude (Opus) session planned the work, assigned tasks, read diffs, re-ran tests and checked
the app on an emulator. Claude, OpenAI Codex (GPT) and Google Antigravity (Gemini) wrote the
code and designed the UI using the `worker` and
`designer` roles. A model from a different provider reviewed
each change.

## Status and limitations

- The app and pinch zoom were tested on physical Android and iOS devices. For the iOS test,
  the owner sideloaded the app onto their own iPhone without a Mac, using a free Apple ID
  with seven-day signing. The iOS build has no notifications.
- Prices are shown as printed by each chain. The app makes no cross-chain price comparisons.
  Gemini can occasionally misread a price, so tap a "Broşürden okundu" result to check the
  original brochure page.
- Chains in a web view depend on their own websites.

## License

All rights reserved. The source code is private, and the published data may not be used in
other apps or services without written permission. See [LICENSE](LICENSE). Brochure content
(images, texts and prices) belongs to the respective chains.

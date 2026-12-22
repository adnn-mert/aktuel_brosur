<div align="center">

<img src="images/hero.png" alt="Çarşı Pazar: home screen, brochure list, product search and shopping list on four phones">

# Çarşı Pazar

**This week's offers from 14 Turkish retail chains, in one app that older adults can use on their own.**

[Türkçe](README.tr.md) · [Download for Android](https://github.com/adnn-mert/aktuel_brosur/releases/latest) · [Screenshots](#screenshots)

</div>

In Turkey, supermarkets publish their weekly deals as *aktüel broşür*: PDFs, images and web pages
spread over a dozen sites, in small print. Çarşı Pazar collects them, makes the products
searchable, and shows everything in large, high-contrast type.

## What it does

- **Brochures from 14 chains:** this week, next week and the past four weeks, with large zoom and
  page buttons next to the usual pinch and double tap.
- **Product search across chains:** type "süt" and see which market sells it and for how much,
  cheapest first.
- **Prices you can trust:** loyalty-card prices, minimum-spend conditions, multi-buy deals and
  VAT-exclusive prices are labelled, never mixed with the shelf price.
- **Shopping list:** add products from any brochure or type your own, grouped by market, with a
  running total that accounts for discounts.\*
- **Notifications** when a chain you follow publishes a new brochure.
- **Works offline:** anything opened once, and the whole shopping list, stays available in the store.

\* Coming in the next release; not in v1.6.0.

## Designed for older adults

The primary user is someone who finds most apps too small and too clever. That shaped every screen:

- Touch targets are at least 56 dp and text is at least 18 sp. Layouts hold up at 200% system font size.
- Text contrast meets WCAG AAA (7:1) in both light and dark themes.
- Every gesture has a visible button. Nothing is hidden behind a swipe or a long press.
- Screen-reader labels throughout, and plain everyday Turkish instead of app jargon.

## Screenshots

<table>
  <tr>
    <td align="center"><img src="images/home.png" width="200" alt="Home screen with search, shopping list and market logos"><br>Home</td>
    <td align="center"><img src="images/chain.png" width="200" alt="A chain's current brochures"><br>Brochures</td>
    <td align="center"><img src="images/viewer.png" width="200" alt="Brochure page with zoom and page buttons"><br>Viewer</td>
    <td align="center"><img src="images/products.png" width="200" alt="Product list with shelf and card prices"><br>Products</td>
  </tr>
  <tr>
    <td align="center"><img src="images/search.png" width="200" alt="Search results from several chains"><br>Search</td>
    <td align="center"><img src="images/list.png" width="200" alt="Shopping list grouped by market with a total"><br>Shopping list</td>
    <td align="center"><img src="images/home_dark.png" width="200" alt="Home screen in dark theme"><br>Dark theme</td>
    <td align="center"><img src="images/home_large.png" width="200" alt="Home screen at 200% font size"><br>200% text</td>
  </tr>
</table>

## How it works

```mermaid
flowchart LR
    W["Chain websites"] --> S["Scraper<br/>Python"]
    S --> V["Read prices<br/>and validate"]
    V --> P["Static JSON<br/>GitHub Pages"]
    P --> A["Çarşı Pazar<br/>Flutter"]
    V --> N["Push notifications<br/>Firebase"]
    N --> A
```

There is no server to run. A scheduled GitHub Actions pipeline collects the brochures several times
a day and publishes a static catalog, which the app reads and caches.

- **One broken source never takes the rest down.** Each chain is isolated. If its site changes, the
  last good data stays online and an issue is opened automatically.
- **Nothing invalid is published.** Output is checked against a JSON Schema before every release of data.
- **Prices read from images are verifiable.** Some chains only publish pictures, so a vision model
  reads those prices. It had to pass a 98% accuracy check against chains that also publish their
  prices as text. In the app these prices are labelled and link to the original page.
- **Polite by design.** The scraper identifies itself, follows `robots.txt`, sends at most one
  request per second to a site, and does not bypass bot protection. Chains that do not allow
  automated access open on their own website inside the app.

**Built with** Flutter, Riverpod, Python, GitHub Actions, GitHub Pages, Firebase Cloud Messaging and
Gemini. More than 2,000 automated tests cover the app and the pipeline.

## Download

Get the APK from the [latest release](https://github.com/adnn-mert/aktuel_brosur/releases/latest).
The **arm64** file is right for most phones; use **armv7** if it does not install on an older one.
Android asks for permission to install apps from outside the store.

## About this repository

This is the public home of the project: the overview, the Android releases and the published data.
The source code is private and can be shown on request, for example in an interview.

Çarşı Pazar is an independent project and is not affiliated with any of the chains. Brochure images,
product names, prices and logos belong to their owners. If you represent a chain and want your
content removed, please [open an issue](https://github.com/adnn-mert/aktuel_brosur/issues).

© 2026 adnn-mert. All rights reserved. See [LICENSE](LICENSE).

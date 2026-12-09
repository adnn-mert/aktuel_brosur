"""Şok: one card per brochure on the "Fırsatlar" page, each linking a vector PDF.

PDF pages are rendered to WebP and published by us. The brochure id contains the PDF's
file name, so a replaced PDF becomes a new brochure while an unchanged one is reused
from the previous output without downloading 20+ MB again.

A clear validity range printed in the PDF wins over its file name and the card.
Published dates from PDF text are carried forward when the pages are reused.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime
from posixpath import basename, splitext
from urllib.parse import unquote, urljoin, urlsplit

import pymupdf
from selectolax.lexbor import LexborHTMLParser, LexborNode

from scraper.core.dates import DateRange, format_range, month_name, parse_date_label
from scraper.core.ids import brochure_id
from scraper.core.media import local_paths
from scraper.core.models import Brochure, BrochureDateSource, BrochureKind
from scraper.core.pdf import matches_render_width, render_pdf_pages
from scraper.core.source import SourceContext, SourceError, SourceResult, fetch
from scraper.core.text import fold_turkish

CHAIN_ID = "sok"
BASE_URL = "https://kurumsal.sokmarket.com.tr/"
PAGE_URL = "https://kurumsal.sokmarket.com.tr/tr/firsatlar"
# A 22 MB PDF on a slow connection needs far longer than an HTML page.
PDF_TIMEOUT = 180.0

# Uploads are named "<8-char base36 timestamp>-<original name>"; the token's digits must
# not be read as days.
_UPLOAD_TOKEN = re.compile(r"^[0-9a-z]{8}-")
_FOLDED_MONTHS = [fold_turkish(month_name(m)) for m in range(1, 13)]


def _mangled_month(name: str) -> re.Pattern[str]:
    # The upload service writes Turkish letters as "_": "aral_k", "kas_m", "may_s".
    chars = [c if fold_turkish(c) == c else f"(?:{fold_turkish(c)}|_)" for c in name.lower()]
    return re.compile("".join(chars))


_FILE_MONTHS = [(_mangled_month(month_name(m)), _FOLDED_MONTHS[m - 1]) for m in range(1, 13)]
# A day right before a month name ("8aralik", "24-kasim"); a bare month ("...aralikfiyatlari")
# says nothing about which week a PDF is for.
_DAY_BEFORE_MONTH = re.compile(r"(?<!\d)\d{1,2}[-_ ]?(?:" + "|".join(_FOLDED_MONTHS) + ")")
# A bare date heading or a brochure-wide validity statement can establish the range.
# "Kampanya ..." footnotes may instead describe a single product's promotion.
_VALIDITY_LINE = re.compile(
    r"(?:(?:fiyatlar|brosur(?:deki fiyatlar)?)\s+)?"
    r"(.+?)(?:\s+(?:tarihleri\s+)?arasinda\s+gecerlidir\b.*|\.?)",
    re.DOTALL,
)
_DATE_SOURCE_NAMES = {
    BrochureDateSource.PDF_TEXT: "the PDF text",
    BrochureDateSource.FILE_NAME: "the file name",
    BrochureDateSource.CARD: "the card",
    None: "no validity range",
}


@dataclass(frozen=True, slots=True)
class SokCard:
    title: str
    date_text: str | None
    pdf_url: str
    image_url: str | None


# --- parsing (pure) --------------------------------------------------------------------


def parse_cards(html: str) -> list[SokCard]:
    """Brochure cards on the Fırsatlar page, in page order, one per distinct PDF.

    Title, date and PDF are all read inside one card. The cards are also serialised in the
    page's Next.js payload, but that sits in <script> text, which is not parsed as markup.
    """
    tree = LexborHTMLParser(html)
    cards: dict[str, SokCard] = {}
    for node in tree.css(".bc-aktual-card"):
        # Lexbor's css() includes the node itself. A wrapper around several cards would
        # mix one card's link with another's date, so only the innermost cards count.
        if len(node.css(".bc-aktual-card")) > 1:
            continue
        link = node if node.tag == "a" else node.css_first("a[href]")
        href = (link.attributes.get("href") or "").strip() if link else ""
        if not href.lower().split("?")[0].endswith(".pdf"):
            continue
        pdf_url = urljoin(BASE_URL, href)
        title_node = node.css_first(".aktual-card-title")
        title = _text(title_node) if title_node else ""
        img = node.css_first("img")
        if not title and img is not None:
            title = (img.attributes.get("alt") or "").strip()
        date_node = node.css_first(".aktual-card-date")
        image = (img.attributes.get("src") or "").strip() if img else ""
        cards.setdefault(
            pdf_url,
            SokCard(
                title=title or "Şok Fırsatları",
                date_text=(_text(date_node) if date_node else "") or None,
                pdf_url=pdf_url,
                image_url=urljoin(BASE_URL, image) if image else None,
            ),
        )
    if not cards:
        raise SourceError("Şok page has no brochure cards with a PDF link (page layout may have changed)")
    return list(cards.values())


def pdf_stem(pdf_url: str) -> str:
    return splitext(basename(unquote(urlsplit(pdf_url).path)))[0]


def file_name_dates(pdf_url: str, today: date) -> DateRange | None:
    """Dates in the PDF's file name, e.g. "mx35kp5k-2-8aral_k" -> 2-8 Aralık; None without a day."""
    name = _UPLOAD_TOKEN.sub("", pdf_stem(pdf_url).lower(), count=1)
    for pattern, folded in _FILE_MONTHS:
        name = pattern.sub(folded, name)
    if not _DAY_BEFORE_MONTH.search(name):
        return None
    return parse_date_label(name, today)


@dataclass(frozen=True, slots=True)
class CardDates:
    card: DateRange | None
    card_label: str | None
    file_name: DateRange | None

    @property
    def range(self) -> DateRange | None:
        return self.file_name or self.card

    @property
    def label(self) -> str | None:
        if self.file_name and self.file_name != self.card:
            return format_range(self.file_name)
        return self.card_label

    @property
    def source(self) -> BrochureDateSource | None:
        if self.file_name:
            return BrochureDateSource.FILE_NAME
        return BrochureDateSource.CARD if self.card else None


def card_dates(card: SokCard, today: date) -> CardDates:
    label = card.date_text or card.title
    printed = parse_date_label(label, today)
    if printed is None and card.date_text:
        label = card.title
        printed = parse_date_label(label, today)
    return CardDates(printed, label if printed else card.date_text, file_name_dates(card.pdf_url, today))


def card_brochure(card: SokCard, today: date, now: datetime, *, dates: CardDates | None = None) -> Brochure:
    """The brochure for ``card`` without pages yet; pages come from the PDF or the previous run."""
    stem = pdf_stem(card.pdf_url)
    dates = dates or card_dates(card, today)
    validity = dates.range
    parts = [validity.valid_from] if validity else []
    bid = brochure_id(CHAIN_ID, *parts, card.title, stem)
    return Brochure(
        id=bid,
        chain_id=CHAIN_ID,
        title=card.title,
        date_label=dates.label,
        valid_from=validity.valid_from if validity else None,
        valid_to=validity.valid_to if validity else None,
        kind=BrochureKind.PAGES,
        cover=None,
        pages=(),
        products_url=None,
        product_count=0,
        source_url=card.pdf_url,
        first_seen=now,
        updated_at=now,
        date_source=dates.source,
    )


def pdf_date_candidates(pdf: bytes, today: date) -> set[DateRange]:
    """Read the cover first. Later pages can describe sections with their own validity."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        dates = _page_dates(doc[0], today)
        if not dates:
            for index in range(1, len(doc)):
                dates.update(_page_dates(doc[index], today))
        return dates


def _page_dates(page: pymupdf.Page, today: date) -> set[DateRange]:
    dates: set[DateRange] = set()
    for _, _, _, _, text, _, _ in page.get_text("blocks", flags=pymupdf.TEXTFLAGS_BLOCKS):
        text = fold_turkish(text.strip())
        # Text within the same block can wrap a range across lines.
        for line in (text, *text.splitlines()):
            match = _VALIDITY_LINE.fullmatch(line.strip())
            if match and (found := parse_date_label(match[1].strip(), today, range_only=True)):
                dates.add(found)
    return dates


def misdated(previous: tuple[Brochure, ...], today: date) -> dict[str, tuple[Brochure, DateRange]]:
    """Earlier brochures whose dates contradict their PDF's file name, by PDF address.

    They were published before the file name was cross-checked. They keep their id (the
    OCR reading and rendered pages are stored under it) and only get the dates fixed.
    """
    out: dict[str, tuple[Brochure, DateRange]] = {}
    for b in previous:
        if b.date_source is not None:
            continue
        in_name = file_name_dates(b.source_url, today)
        if in_name and (b.valid_from, b.valid_to) != tuple(in_name):
            out[b.source_url] = (b, in_name)
    return out


def redated(b: Brochure, dates: DateRange, source: BrochureDateSource) -> Brochure:
    return replace(
        b, valid_from=dates.valid_from, valid_to=dates.valid_to, date_label=format_range(dates), date_source=source
    )


def _describe_dates(dates: DateRange | None, label: str | None = None) -> str:
    if dates is None:
        return f"{label!r} (no parseable date)" if label else "no date range"
    return f"{(label or format_range(dates))!r} ({dates.valid_from} to {dates.valid_to})"


def _text(node: LexborNode) -> str:
    # The title is split with <br>; a separator keeps "Haftanın" and "Fırsatları" apart.
    return " ".join(node.text(deep=True, separator=" ").split())


# --- network ---------------------------------------------------------------------------


class SokSource:
    chain_id = CHAIN_ID

    def collect(self, ctx: SourceContext) -> SourceResult:
        cards = parse_cards(fetch(ctx.http, PAGE_URL).text)
        previous = ctx.previous_by_id()
        previous_by_url = {b.source_url: b for b in ctx.previous}
        wrong = misdated(ctx.previous, ctx.today)
        brochures: list[Brochure] = []
        warnings: list[str] = []
        reused = 0
        for card in cards:
            dates = card_dates(card, ctx.today)
            draft = card_brochure(card, ctx.today, ctx.now, dates=dates)
            old = previous_by_url.get(card.pdf_url) or previous.get(draft.id)
            pdf_text = "not inspected"
            pdf_issue = None
            if old is not None:
                draft = replace(draft, id=old.id)
                if old.date_source == BrochureDateSource.PDF_TEXT:
                    draft = replace(
                        draft,
                        date_source=old.date_source,
                        date_label=old.date_label,
                        valid_from=old.valid_from,
                        valid_to=old.valid_to,
                    )
                    pdf_text = f"{old.date_label!r} ({old.valid_from} to {old.valid_to}, saved from an earlier run)"
            if old is not None and local_paths(old) and matches_render_width(old.pages) and ctx.media.reuse(old):
                draft = replace(draft, pages=old.pages, cover=old.cover)
                reused += 1
            else:
                pdf = fetch(ctx.http, card.pdf_url, timeout=PDF_TIMEOUT).content
                rendered = render_pdf_pages(pdf)
                try:
                    candidates = pdf_date_candidates(pdf, ctx.today)
                except (RuntimeError, pymupdf.mupdf.FzErrorBase) as exc:
                    pdf_issue = f"text extraction failed ({type(exc).__name__})"
                else:
                    if len(candidates) == 1:
                        parsed = candidates.pop()
                        draft = redated(draft, parsed, BrochureDateSource.PDF_TEXT)
                        pdf_text = _describe_dates(parsed)
                    elif candidates:
                        pdf_issue = "ambiguous validity ranges: " + ", ".join(map(_describe_dates, sorted(candidates)))
                    else:
                        pdf_issue = "no clear validity range"
                pages = ctx.media.write_pages(CHAIN_ID, draft.id, rendered)
                draft = replace(draft, pages=tuple(pages), cover=pages[0])
            differs = any(r is not None and r != (draft.valid_from, draft.valid_to) for r in (dates.card, dates.file_name))
            if pdf_issue or differs:
                chosen_source = _DATE_SOURCE_NAMES[draft.date_source]
                if pdf_issue and draft.date_source == BrochureDateSource.PDF_TEXT:
                    chosen_source = f"the previously extracted date {pdf_text}"
                warnings.append(
                    f"{pdf_stem(card.pdf_url)}: PDF text says {pdf_issue or pdf_text}, "
                    f"file name says {_describe_dates(dates.file_name)}, "
                    f"card says {_describe_dates(dates.card, dates.card_label)}; "
                    f"using {chosen_source}"
                )
            brochures.append(draft)
        # A misdated brochure the page no longer lists would otherwise stay in the archive
        # with its wrong dates until they run out, so it is corrected here once.
        listed = {b.id for b in brochures}
        for old, dates in wrong.values():
            if old.id not in listed and local_paths(old) and ctx.media.reuse(old):
                brochures.append(redated(old, dates, BrochureDateSource.FILE_NAME))
                warnings.append(
                    f"{old.id}: dates corrected using the file name {_describe_dates(dates)}; "
                    f"PDF text not inspected, previous card dates were "
                    f"{old.date_label!r} ({old.valid_from} to {old.valid_to})"
                )
        if reused:
            warnings.insert(0, f"{reused} PDFs reused from the previous run")
        return SourceResult(brochures=brochures, warnings=warnings)

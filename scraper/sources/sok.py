"""Şok: one card per brochure on the "Fırsatlar" page, each linking a vector PDF.

PDF pages are rendered to WebP and published by us. The brochure id contains the PDF's
file name, so a replaced PDF becomes a new brochure while an unchanged one is reused
from the previous output without downloading 20+ MB again.

The PDF's file name usually carries its dates ("mx35kp5k-2-8aral_k.pdf"). The card's
printed date is typed into the site separately and has been wrong: from 30 November 2026
the "Haftanın Fırsatları" card for the 2-8 Aralık PDF said "1 - 31 Aralık". When the
two disagree the file name wins, because it travels with the PDF whose pages we publish.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime
from posixpath import basename, splitext
from urllib.parse import unquote, urljoin, urlsplit

from selectolax.lexbor import LexborHTMLParser, LexborNode

from scraper.core.dates import DateRange, format_range, month_name, parse_date_label
from scraper.core.ids import brochure_id
from scraper.core.media import local_paths
from scraper.core.models import Brochure, BrochureKind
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
    range: DateRange | None
    label: str | None
    # Set when the card's printed date was overruled by the file name.
    conflict: str | None = None


def card_dates(card: SokCard, today: date) -> CardDates:
    printed = (parse_date_label(card.date_text, today) if card.date_text else None) or parse_date_label(
        card.title, today
    )
    in_name = file_name_dates(card.pdf_url, today)
    if printed and in_name and printed != in_name:
        label = format_range(in_name)
        said = card.date_text or card.title
        conflict = f"{pdf_stem(card.pdf_url)}: card says {said!r}, file name says {label!r}; using the file name"
        return CardDates(in_name, label, conflict)
    if printed:
        return CardDates(printed, card.date_text)
    return CardDates(in_name or parse_date_label(pdf_stem(card.pdf_url), today), card.date_text)


def card_brochure(card: SokCard, today: date, now: datetime) -> Brochure:
    """The brochure for ``card`` without pages yet; pages come from the PDF or the previous run."""
    stem = pdf_stem(card.pdf_url)
    dates = card_dates(card, today)
    parts: list[str | date] = [dates.range.valid_from] if dates.range else []
    bid = brochure_id(CHAIN_ID, *parts, card.title, stem)
    return Brochure(
        id=bid,
        chain_id=CHAIN_ID,
        title=card.title,
        date_label=dates.label,
        valid_from=dates.range.valid_from if dates.range else None,
        valid_to=dates.range.valid_to if dates.range else None,
        kind=BrochureKind.PAGES,
        cover=None,
        pages=(),
        products_url=None,
        product_count=0,
        source_url=card.pdf_url,
        first_seen=now,
        updated_at=now,
    )


def misdated(previous: tuple[Brochure, ...], today: date) -> dict[str, tuple[Brochure, DateRange]]:
    """Earlier brochures whose dates contradict their PDF's file name, by PDF address.

    They were published before the file name was cross-checked. They keep their id (the
    OCR reading and rendered pages are stored under it) and only get the dates fixed.
    """
    out: dict[str, tuple[Brochure, DateRange]] = {}
    for b in previous:
        in_name = file_name_dates(b.source_url, today)
        if in_name and (b.valid_from, b.valid_to) != tuple(in_name):
            out[b.source_url] = (b, in_name)
    return out


def redated(b: Brochure, dates: DateRange) -> Brochure:
    return replace(b, valid_from=dates.valid_from, valid_to=dates.valid_to, date_label=format_range(dates))


def _text(node: LexborNode) -> str:
    # The title is split with <br>; a separator keeps "Haftanın" and "Fırsatları" apart.
    return " ".join(node.text(deep=True, separator=" ").split())


# --- network ---------------------------------------------------------------------------


class SokSource:
    chain_id = CHAIN_ID

    def collect(self, ctx: SourceContext) -> SourceResult:
        cards = parse_cards(fetch(ctx.http, PAGE_URL).text)
        previous = ctx.previous_by_id()
        wrong = misdated(ctx.previous, ctx.today)
        brochures: list[Brochure] = []
        warnings: list[str] = []
        reused = 0
        for card in cards:
            draft = card_brochure(card, ctx.today, ctx.now)
            if conflict := card_dates(card, ctx.today).conflict:
                warnings.append(conflict)
            if draft.id not in previous and card.pdf_url in wrong:
                draft = replace(draft, id=wrong[card.pdf_url][0].id)
            old = previous.get(draft.id)
            reusable = old is not None and local_paths(old) and matches_render_width(old.pages)
            if reusable and ctx.media.reuse(old):
                brochures.append(replace(draft, pages=old.pages, cover=old.cover))
                reused += 1
                continue
            pdf = fetch(ctx.http, card.pdf_url, timeout=PDF_TIMEOUT).content
            pages = ctx.media.write_pages(CHAIN_ID, draft.id, render_pdf_pages(pdf))
            brochures.append(replace(draft, pages=tuple(pages), cover=pages[0]))
        # A misdated brochure the page no longer lists would otherwise stay in the archive
        # with its wrong dates until they run out, so it is corrected here once.
        listed = {b.id for b in brochures}
        for old, dates in wrong.values():
            if old.id not in listed and local_paths(old) and ctx.media.reuse(old):
                brochures.append(redated(old, dates))
                warnings.append(f"{old.id}: dates corrected to {format_range(dates)!r} from the file name")
        if reused:
            warnings.insert(0, f"{reused} PDFs reused from the previous run")
        return SourceResult(brochures=brochures, warnings=warnings)

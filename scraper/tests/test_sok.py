from __future__ import annotations

import json
from datetime import UTC, date, datetime

import pymupdf
import pytest

from scraper.chains import CHAINS
from scraper.core.media import MediaWriter
from scraper.core.models import BrochureDateSource
from scraper.core.pipeline import run
from scraper.core.source import SourceContext, SourceError
from scraper.sources import sok
from scraper.sources.sok import PAGE_URL, SokCard, SokSource, card_brochure, parse_cards, pdf_stem
from scraper.tests.conftest import fixture_text, make_pdf, mock_http

TODAY = date(2026, 11, 13)
NOW = datetime(2026, 11, 13, 9, 0, tzinfo=UTC)
PDF_WEEK = "https://kurumsal.sokmarket.com.tr/uploads/pdf/mwajrdpq-18-24kasim.pdf"
PDF_WEEKEND = "https://kurumsal.sokmarket.com.tr/uploads/pdf/mwajlev6-21-24kasim.pdf"
ID_WEEK = "sok-2026-11-18-haftanin-firsatlari-mwajrdpq-18-24kasim"
ID_WEEKEND = "sok-2026-11-21-hafta-sonu-firsatlari-mwajlev6-21-24kasim"


def _page() -> str:
    return fixture_text("sok", "firsatlar.html")


def test_parse_cards() -> None:
    cards = parse_cards(_page())
    assert cards == [
        SokCard(
            title="Haftanın Fırsatları",
            date_text="18 - 24 Kasım 2026",
            pdf_url=PDF_WEEK,
            image_url="https://kurumsal.sokmarket.com.tr/uploads/firsatlar/mwakcr02-18-24kasim.webp",
        ),
        SokCard(
            title="Hafta Sonu Fırsatları",
            date_text="21 - 24 Kasım 2026",
            pdf_url=PDF_WEEKEND,
            image_url="https://kurumsal.sokmarket.com.tr/uploads/firsatlar/mwajkvmt-21-24kasim.webp",
        ),
    ]


def test_card_brochure() -> None:
    b = card_brochure(parse_cards(_page())[0], TODAY, NOW)
    assert b.id == ID_WEEK
    assert (b.valid_from, b.valid_to) == (date(2026, 11, 18), date(2026, 11, 24))
    assert (b.title, b.date_label, b.source_url) == ("Haftanın Fırsatları", "18 - 24 Kasım 2026", PDF_WEEK)


def test_dates_fall_back_to_the_file_name() -> None:
    card = SokCard("Fırsatlar", None, "https://kurumsal.sokmarket.com.tr/uploads/pdf/abc12-28ekim-03kasim.pdf", None)
    b = card_brochure(card, TODAY, NOW)
    assert (b.valid_from, b.valid_to) == (date(2026, 10, 28), date(2026, 11, 3))
    assert pdf_stem(card.pdf_url) == "abc12-28ekim-03kasim"
    assert b.id == "sok-2026-10-28-firsatlar-abc12-28ekim-03kasim"


def test_new_pdf_address_is_a_new_brochure() -> None:
    card = parse_cards(_page())[0]
    moved = SokCard(card.title, card.date_text, PDF_WEEK.replace("mwajrdpq", "zz99"), card.image_url)
    assert card_brochure(card, TODAY, NOW).id != card_brochure(moved, TODAY, NOW).id


@pytest.mark.parametrize("html", ["", "<html><body><div class='bc-aktual-card'>no link</div></body></html>"])
def test_unrelated_html_raises(html: str) -> None:
    with pytest.raises(SourceError, match="layout"):
        parse_cards(html)


def _routes() -> dict[str, object]:
    return {PAGE_URL: _page(), PDF_WEEK: make_pdf(3), PDF_WEEKEND: make_pdf(2)}


def test_collect_renders_pdf_pages(tmp_path) -> None:
    ctx = SourceContext(http=mock_http(_routes()), today=TODAY, now=NOW, media=MediaWriter(tmp_path, None))
    result = SokSource().collect(ctx)
    week, weekend = result.brochures
    assert (week.id, weekend.id) == (ID_WEEK, ID_WEEKEND)
    assert [p.url for p in week.pages] == [f"media/sok/{ID_WEEK}/p0{i}.webp" for i in (1, 2, 3)]
    assert all(p.w == 2000 and p.h == round(842 * 2000 / 595) for p in week.pages)
    assert week.cover == week.pages[0]
    assert len(weekend.pages) == 2
    assert (tmp_path / f"media/sok/{ID_WEEKEND}/p02.webp").is_file()


def test_collect_reports_a_missing_pdf(tmp_path) -> None:
    routes = _routes()
    del routes[PDF_WEEKEND]
    ctx = SourceContext(http=mock_http(routes), today=TODAY, now=NOW, media=MediaWriter(tmp_path, None))
    with pytest.raises(SourceError, match="HTTP 404"):
        SokSource().collect(ctx)


def test_second_run_does_not_download_pdfs_again(tmp_path) -> None:
    out = tmp_path / "out"
    calls: list[str] = []
    http = mock_http(_routes(), calls)
    first = run([SokSource()], CHAINS, out, out, TODAY, NOW, http=http)
    assert first.exit_code == 0
    assert calls == [PAGE_URL, PDF_WEEK, PDF_WEEKEND]
    catalog_before = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    page_before = (out / f"media/sok/{ID_WEEK}/p01.webp").read_bytes()

    calls.clear()
    later = datetime(2026, 11, 13, 15, 0, tzinfo=UTC)
    second = run([SokSource()], CHAINS, out, out, TODAY, later, http=http)
    assert second.exit_code == 0
    assert calls == [PAGE_URL]
    assert second.new_brochure_ids == []
    assert "2 PDFs reused from the previous run" in second.sources[0].warnings

    catalog_after = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    assert (out / f"media/sok/{ID_WEEK}/p01.webp").read_bytes() == page_before
    # Only the run timestamps move; brochures (first_seen, updated_at, pages) stay identical.
    assert catalog_after["brochures"] == catalog_before["brochures"]
    assert catalog_after["generated_at"] == "2026-11-13T15:00:00Z"


def test_media_from_an_older_width_is_rendered_again(tmp_path, monkeypatch) -> None:
    out = tmp_path / "out"
    calls: list[str] = []
    http = mock_http(_routes(), calls)
    real_render = sok.render_pdf_pages
    # The previous output was produced while pages were 1600 px wide.
    monkeypatch.setattr(sok, "render_pdf_pages", lambda pdf: real_render(pdf, target_width=1600))
    run([SokSource()], CHAINS, out, out, TODAY, NOW, http=http)
    old = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    assert {p["w"] for b in old["brochures"] for p in b["pages"]} == {1600}

    monkeypatch.setattr(sok, "render_pdf_pages", real_render)
    calls.clear()
    later = datetime(2026, 11, 13, 15, 0, tzinfo=UTC)
    run([SokSource()], CHAINS, out, out, TODAY, later, http=http)
    assert calls == [PAGE_URL, PDF_WEEK, PDF_WEEKEND]
    new = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    assert {p["w"] for b in new["brochures"] for p in b["pages"]} == {2000}
    week = next(b for b in new["brochures"] if b["id"] == ID_WEEK)
    assert week["first_seen"] == "2026-11-13T09:00:00Z" and week["updated_at"] == "2026-11-13T15:00:00Z"
    assert sorted(p.name for p in (out / "media/sok" / ID_WEEK).iterdir()) == ["p01.webp", "p02.webp", "p03.webp"]

    # Once at the current width, the next run reuses it again.
    calls.clear()
    run([SokSource()], CHAINS, out, out, TODAY, later, http=http)
    assert calls == [PAGE_URL]


# --- December 2026: card date vs. file name ----------------------------------------------

DEC_TODAY = date(2026, 12, 9)
DEC_NOW = datetime(2026, 12, 9, 8, 30, tzinfo=UTC)
PDF_DEC_WEEK = "https://kurumsal.sokmarket.com.tr/uploads/pdf/mx35kp5k-2-8aral_k.pdf"
PDF_LAST_YEAR = "https://kurumsal.sokmarket.com.tr/uploads/pdf/mxft5730-gecenseneninaralikfiyatlari.pdf"
PDF_NEXT_WEEK = "https://kurumsal.sokmarket.com.tr/uploads/pdf/mxfu3dch-9-15aralik.pdf"
# The id the brochure was published under while its card said "1 - 31 Aralık".
ID_DEC_WEEK = "sok-2026-12-01-haftanin-firsatlari-mx35kp5k-2-8aral-k"


def _december_page() -> str:
    return fixture_text("sok", "firsatlar-2026-12-09.html")


def _card_html(title: str, date_text: str | None, pdf: str) -> str:
    date_div = f'<div class="aktual-card-date">{date_text}</div>' if date_text else ""
    return (
        f'<div class="flex flex-col gap-sm h-full flex-1"><a href="{pdf}" class="bc-aktual-card">'
        f'<div class="aktual-card-header"><div><h3 class="aktual-card-title">{title}</h3>{date_div}</div></div>'
        f'<div class="aktual-card-content"><img src="/uploads/firsatlar/x.webp" alt="{title}"/></div></a></div>'
    )


# What the page showed from 30 November: the weekly card carried the month-long date.
MISDATED_PAGE = (
    "<html><body><main>"
    + _card_html("Haftanın<br/>Fırsatları", "1 - 31 Aralık", "/uploads/pdf/mx35kp5k-2-8aral_k.pdf")
    + "</main></body></html>"
)


def test_parse_cards_takes_each_field_from_its_own_card() -> None:
    # The same cards also sit in the Next.js payload (<script> text); they are not counted twice.
    assert parse_cards(_december_page()) == [
        SokCard(
            title="Hoşgeldin 2025 Geçen Senenin Aralık Fiyatları",
            date_text="1 - 31 Aralık 2026",
            pdf_url=PDF_LAST_YEAR,
            image_url="https://kurumsal.sokmarket.com.tr/uploads/firsatlar/mx35jkn8-WhatsApp_Image_2026-11-30_at_10_20_41__1_.webp",
        ),
        SokCard(
            title="Haftanın Fırsatları",
            date_text="9 - 15 Aralık 2026",
            pdf_url=PDF_NEXT_WEEK,
            image_url="https://kurumsal.sokmarket.com.tr/uploads/firsatlar/mxfugpta-9-15aralik.webp",
        ),
    ]


def test_a_wrapper_around_cards_does_not_mix_their_fields() -> None:
    # Read as one card, the wrapper would pair the first card's PDF with the second one's date.
    html = (
        '<div class="bc-aktual-card">'
        + _card_html("Haftanın Fırsatları", None, "/uploads/pdf/a-9-15aralik.pdf")
        + _card_html("Aralık Fiyatları", "1 - 31 Aralık 2026", "/uploads/pdf/b-aralikfiyatlari.pdf")
        + "</div>"
    )
    cards = parse_cards(html)
    assert [(c.title, c.date_text, pdf_stem(c.pdf_url)) for c in cards] == [
        ("Haftanın Fırsatları", None, "a-9-15aralik"),
        ("Aralık Fiyatları", "1 - 31 Aralık 2026", "b-aralikfiyatlari"),
    ]


@pytest.mark.parametrize(
    ("stem", "expected"),
    [
        ("mx35kp5k-2-8aral_k", (date(2026, 12, 2), date(2026, 12, 8))),
        ("mwajrdpq-18-24kasim", (date(2026, 11, 18), date(2026, 11, 24))),
        ("mwubt3hf-25kas_m-1aral_k", (date(2026, 11, 25), date(2026, 12, 1))),
        ("mxfu3dch-9-15aralik", (date(2026, 12, 9), date(2026, 12, 15))),
        ("abc12-28ekim-03kasim", (date(2026, 10, 28), date(2026, 11, 3))),
        ("mxft5730-gecenseneninaralikfiyatlari", None),
        ("mx35kp5k-aral_k-firsatlari", None),
    ],
)
def test_file_name_dates(stem: str, expected: tuple[date, date] | None) -> None:
    found = sok.file_name_dates(f"https://kurumsal.sokmarket.com.tr/uploads/pdf/{stem}.pdf", DEC_TODAY)
    assert (tuple(found) if found else None) == expected


def test_card_date_that_contradicts_the_file_name_is_overruled() -> None:
    card = parse_cards(MISDATED_PAGE)[0]
    b = card_brochure(card, date(2026, 11, 30), DEC_NOW)
    assert (b.valid_from, b.valid_to, b.date_label) == (date(2026, 12, 2), date(2026, 12, 8), "2-8 Aralık")
    assert (b.title, b.source_url) == ("Haftanın Fırsatları", PDF_DEC_WEEK)
    assert b.date_source == BrochureDateSource.FILE_NAME


def test_card_date_is_kept_when_the_file_name_agrees_or_has_none() -> None:
    last_year, next_week = (card_brochure(c, DEC_TODAY, DEC_NOW) for c in parse_cards(_december_page()))
    assert (last_year.valid_from, last_year.valid_to) == (date(2026, 12, 1), date(2026, 12, 31))
    assert last_year.date_label == "1 - 31 Aralık 2026"
    assert last_year.title == "Hoşgeldin 2025 Geçen Senenin Aralık Fiyatları"
    assert (next_week.valid_from, next_week.valid_to) == (date(2026, 12, 9), date(2026, 12, 15))
    assert next_week.id == "sok-2026-12-09-haftanin-firsatlari-mxfu3dch-9-15aralik"


def _publish_misdated(out, http, monkeypatch) -> dict:
    """The output as the scraper wrote it before the file name was cross-checked."""
    with monkeypatch.context() as m:
        m.setattr(sok, "file_name_dates", lambda _url, _today: None)
        then = datetime(2026, 11, 30, 13, 31, tzinfo=UTC)
        first = run([SokSource()], CHAINS, out, out, then.date(), then, http=http)
    assert first.exit_code == 0
    catalog = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    [b] = catalog["brochures"]
    assert (b["id"], b["valid_from"], b["valid_to"]) == (ID_DEC_WEEK, "2026-12-01", "2026-12-31")
    del b["date_source"]
    (out / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    return b


def test_misdated_brochure_gone_from_the_page_is_corrected_under_its_id(tmp_path, monkeypatch) -> None:
    out = tmp_path / "out"
    calls: list[str] = []
    routes: dict[str, object] = {PAGE_URL: MISDATED_PAGE, PDF_DEC_WEEK: make_pdf(3)}
    routes |= {PDF_LAST_YEAR: make_pdf(2), PDF_NEXT_WEEK: make_pdf(2)}
    http = mock_http(routes, calls)
    before = _publish_misdated(out, http, monkeypatch)
    page_before = (out / f"media/sok/{ID_DEC_WEEK}/p01.webp").read_bytes()

    routes[PAGE_URL] = _december_page()
    calls.clear()
    second = run([SokSource()], CHAINS, out, out, DEC_TODAY, DEC_NOW, http=http)
    assert second.exit_code == 0
    # The corrected brochure's PDF is not downloaded again.
    assert calls == [PAGE_URL, PDF_LAST_YEAR, PDF_NEXT_WEEK]
    catalog = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    by_id = {b["id"]: b for b in catalog["brochures"]}
    fixed = by_id[ID_DEC_WEEK]
    assert (fixed["valid_from"], fixed["valid_to"]) == ("2026-12-02", "2026-12-08")
    assert fixed["date_label"] == "2-8 Aralık"
    assert fixed["pages"] == before["pages"] and fixed["first_seen"] == before["first_seen"]
    assert (out / f"media/sok/{ID_DEC_WEEK}/p01.webp").read_bytes() == page_before
    assert any("dates corrected" in w for w in second.sources[0].warnings)
    assert ID_DEC_WEEK not in second.new_brochure_ids
    titles = sorted(b["title"] for b in catalog["brochures"])
    assert titles == ["Haftanın Fırsatları", "Haftanın Fırsatları", "Hoşgeldin 2025 Geçen Senenin Aralık Fiyatları"]

    # Once corrected it is left alone: an ordinary archived brochure.
    third = run([SokSource()], CHAINS, out, out, DEC_TODAY, DEC_NOW, http=http)
    assert not any("dates corrected" in w for w in third.sources[0].warnings)
    again = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    assert again["brochures"] == catalog["brochures"]


def test_misdated_brochure_still_listed_keeps_its_id(tmp_path, monkeypatch) -> None:
    out = tmp_path / "out"
    calls: list[str] = []
    http = mock_http({PAGE_URL: MISDATED_PAGE, PDF_DEC_WEEK: make_pdf(3)}, calls)
    _publish_misdated(out, http, monkeypatch)

    calls.clear()
    second = run([SokSource()], CHAINS, out, out, date(2026, 12, 1), DEC_NOW, http=http)
    assert calls == [PAGE_URL]
    [b] = json.loads((out / "catalog.json").read_text(encoding="utf-8"))["brochures"]
    assert (b["id"], b["valid_from"], b["valid_to"], b["date_label"]) == (
        ID_DEC_WEEK,
        "2026-12-02",
        "2026-12-08",
        "2-8 Aralık",
    )
    assert any("using the file name" in w for w in second.sources[0].warnings)


def _text_pdf(*pages: tuple[str, ...]) -> bytes:
    with pymupdf.open() as doc:
        font = pymupdf.Font("cjk")
        for lines in pages:
            page = doc.new_page()
            page.insert_font(fontname="noto", fontbuffer=font.buffer)
            for i, line in enumerate(lines):
                page.insert_text((50, 60 + 55 * i), line, fontname="noto", fontsize=13)
        doc.subset_fonts()
        return doc.tobytes(deflate=True)


def test_pdf_cover_beats_file_name_and_card_and_survives_archiving(tmp_path) -> None:
    out = tmp_path / "out"
    calls: list[str] = []
    pdf = _text_pdf(
        (
            "3 – 9 ARALIK 2026 TARİHLERİ ARASINDA GEÇERLİDİR",
            "Kampanya 3 Aralık 2026 - 3 Şubat 2027 tarihleri arasında geçerlidir.",
            "Fiyatlar 3 - 9 Aralık 2026 tarihleri arasında geçerlidir. Stoklarla sınırlıdır.",
        ),
        ("12 - 15 ARALIK 2026 TARİHLERİ ARASINDA GEÇERLİDİR",),
    )
    routes: dict[str, object] = {PAGE_URL: MISDATED_PAGE, PDF_DEC_WEEK: pdf, PDF_NEXT_WEEK: make_pdf(1)}
    http = mock_http(routes, calls)
    first = run([SokSource()], CHAINS, out, out, DEC_TODAY, DEC_NOW, http=http)
    assert first.exit_code == 0
    assert calls == [PAGE_URL, PDF_DEC_WEEK]
    [b] = json.loads((out / "catalog.json").read_text(encoding="utf-8"))["brochures"]
    assert b["id"] == "sok-2026-12-02-haftanin-firsatlari-mx35kp5k-2-8aral-k"
    assert (b["date_source"], b["date_label"], b["valid_from"], b["valid_to"]) == (
        "pdf_text", "3-9 Aralık", "2026-12-03", "2026-12-09",
    )
    [warning] = first.sources[0].warnings
    assert "PDF text says '3-9 Aralık'" in warning
    assert "file name says '2-8 Aralık'" in warning
    assert "card says '1 - 31 Aralık'" in warning
    assert "using the PDF text" in warning

    routes[PAGE_URL] = _card_html("Diğer Fırsatlar", "9 - 15 Aralık", PDF_NEXT_WEEK)
    del routes[PDF_DEC_WEEK]
    calls.clear()
    second = run([SokSource()], CHAINS, out, out, DEC_TODAY, DEC_NOW, http=http)
    assert second.exit_code == 0
    assert calls == [PAGE_URL, PDF_NEXT_WEEK]
    archived = json.loads((out / "catalog.json").read_text(encoding="utf-8"))["brochures"]
    assert b in archived


@pytest.mark.parametrize(
    ("pages", "url", "source", "expected", "warning"),
    [
        (
            (("2 - 8 Aralık 2026", "9 - 15 Aralık 2026"),),
            PDF_DEC_WEEK, BrochureDateSource.FILE_NAME, (2, 8), "ambiguous validity ranges",
        ),
        (
            (("ŞOK Fırsatları",), ("2 - 8 Aralık 2026",), ("9 - 15 Aralık 2026",)),
            PDF_DEC_WEEK, BrochureDateSource.FILE_NAME, (2, 8), "ambiguous validity ranges",
        ),
        (
            (("Kampanya 2 - 8 Aralık 2026 tarihleri arasında geçerlidir.", "9 Aralık 2026", "Aralık 2026"),),
            PDF_DEC_WEEK, BrochureDateSource.FILE_NAME, (2, 8), "no clear validity range",
        ),
        (
            (("Stoklarla sınırlıdır.",),),
            PDF_LAST_YEAR, BrochureDateSource.CARD, (1, 31), "no clear validity range",
        ),
    ],
)
def test_pdf_without_a_clear_validity_range_falls_back(tmp_path, pages, url, source, expected, warning) -> None:
    card = _card_html("Haftanın Fırsatları", "1 - 31 Aralık 2026", url)
    http = mock_http({PAGE_URL: card, url: _text_pdf(*pages)})
    ctx = SourceContext(http=http, today=DEC_TODAY, now=DEC_NOW, media=MediaWriter(tmp_path, None))
    result = SokSource().collect(ctx)
    [b] = result.brochures
    assert b.date_source == source
    assert (b.valid_from, b.valid_to) == tuple(date(2026, 12, day) for day in expected)
    [message] = result.warnings
    assert warning in message
    assert "file name says" in message and "card says" in message


def test_reuse_keeps_pdf_dates_and_id_when_card_changes(tmp_path) -> None:
    out = tmp_path / "out"
    calls: list[str] = []
    first_card = _card_html("Haftanın Fırsatları", "1 - 31 Aralık 2026", PDF_LAST_YEAR)
    pdf = _text_pdf(("ŞOK Fırsatları",), ("28 Kasım - 1 Aralık",))
    routes: dict[str, object] = {PAGE_URL: first_card, PDF_LAST_YEAR: pdf}
    http = mock_http(routes, calls)
    first = run([SokSource()], CHAINS, out, out, DEC_TODAY, DEC_NOW, http=http)
    assert first.exit_code == 0
    [b] = json.loads((out / "catalog.json").read_text(encoding="utf-8"))["brochures"]
    assert (b["date_source"], b["date_label"], b["valid_from"], b["valid_to"]) == (
        "pdf_text", "28 Kasım-1 Aralık", "2026-11-28", "2026-12-01",
    )

    routes[PAGE_URL] = _card_html("Yeni Başlık", "2 - 8 Aralık 2026", PDF_LAST_YEAR)
    del routes[PDF_LAST_YEAR]
    calls.clear()
    second = run([SokSource()], CHAINS, out, out, DEC_TODAY, DEC_NOW, http=http)
    assert second.exit_code == 0
    assert calls == [PAGE_URL]
    assert second.new_brochure_ids == []
    [reused] = json.loads((out / "catalog.json").read_text(encoding="utf-8"))["brochures"]
    assert reused == b | {"title": "Yeni Başlık"}
    assert "using the PDF text" in second.sources[0].warnings[-1]

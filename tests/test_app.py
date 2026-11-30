"""Tests for src/app.py — Flask routes."""

import re


# ── Helpers ────────────────────────────────────────────────────────────────
#
# A status code on its own says nothing about whether a feature works, so
# these helpers read the values the page actually rendered.

RESULT_ITEM = re.compile(r'<article class="result-item">')
RESULT_JOURNAL = re.compile(r'<span class="journal">([^<]*)</span>')
RESULT_DATE = re.compile(r'<span class="date">([^<]*)</span>')
REPORTED_TOTAL = re.compile(r"Found (\d+) results")
REPORTED_PAGE = re.compile(r"Page (\d+) of (\d+)")


def count_result_items(html):
    """Number of result cards the page rendered."""
    return len(RESULT_ITEM.findall(html))


def reported_total(html):
    """The result count the page's summary line claims."""
    match = REPORTED_TOTAL.search(html)
    assert match is not None, "the page did not report a result count"
    return int(match.group(1))


def reported_page(html):
    """The (page, total_pages) pair the page's summary line claims."""
    match = REPORTED_PAGE.search(html)
    assert match is not None, "the page did not report its pagination"
    return int(match.group(1)), int(match.group(2))


def selected_option(html, option):
    """The value of the ``option`` element the page marked as selected."""
    match = re.search(r'<option value="%s" selected>' % re.escape(option), html)
    assert match is not None, "no %r option was selected" % option
    return match.group(0)


def result_journals(html):
    """The journal of every result card on the page."""
    return RESULT_JOURNAL.findall(html)


def result_dates(html):
    """The publication date of every result card on the page."""
    return RESULT_DATE.findall(html)


# ── No-index state ──────────────────────────────────────────────────────────

def test_home_no_index(flask_client_no_index):
    resp = flask_client_no_index.get("/")
    assert resp.status_code == 200
    assert b"Setup Required" in resp.data


def test_search_no_index(flask_client_no_index):
    resp = flask_client_no_index.get("/search?q=vaccine")
    assert resp.status_code == 200
    assert b"Setup Required" in resp.data


# ── With-index state ────────────────────────────────────────────────────────

def test_home_with_index(flask_client_with_index):
    resp = flask_client_with_index.get("/")
    assert resp.status_code == 200
    assert b"COVID-19 Research Search Engine" in resp.data


def test_search_valid_query(flask_client_with_index):
    resp = flask_client_with_index.get("/search?q=vaccine")
    assert resp.status_code == 200
    assert b"vaccine" in resp.data.lower()
    assert b"results" in resp.data.lower()


def test_search_with_pagination(flask_client_with_index):
    resp = flask_client_with_index.get("/search?q=COVID&page=1")
    assert resp.status_code == 200
    assert b"Page 1" in resp.data


def test_the_reported_total_matches_the_results_that_were_rendered(
        flask_client_with_index):
    """The summary count and the result cards agree.

    A count that is computed from a different source than the list can
    be rendered will disagree with it, and the page becomes misleading.
    """
    resp = flask_client_with_index.get("/search?q=vaccine")
    html = resp.data.decode()

    assert reported_total(html) == count_result_items(html)


# ── Empty / whitespace queries ──────────────────────────────────────────────

def test_search_empty_query(flask_client_with_index):
    resp = flask_client_with_index.get("/search?q=")
    assert resp.status_code == 200
    assert b"COVID-19 Research Search Engine" in resp.data


def test_search_whitespace_query(flask_client_with_index):
    resp = flask_client_with_index.get("/search?q=%20%20%20")
    assert resp.status_code == 200
    assert b"COVID-19 Research Search Engine" in resp.data


# ── Malformed / special queries ─────────────────────────────────────────────

def test_search_malformed_query(flask_client_with_index):
    """A malformed query is answered, not rejected and not an error."""
    resp = flask_client_with_index.get('/search?q=%22%22%22')
    html = resp.data.decode()

    assert resp.status_code == 200
    # The query is reported as matching nothing rather than as having
    # failed: an error here would mean the parser raised.
    assert reported_total(html) == 0
    assert b"No results found" in resp.data
    assert b"results-error" not in resp.data


def test_search_special_characters(flask_client_with_index):
    """A hyphenated term is still searched, not treated as a dash."""
    resp = flask_client_with_index.get("/search?q=COVID-19")
    html = resp.data.decode()

    assert resp.status_code == 200
    assert reported_total(html) > 0
    assert count_result_items(html) == reported_total(html)


# ── About page ──────────────────────────────────────────────────────────────

def test_about_page(flask_client_with_index):
    resp = flask_client_with_index.get("/about")
    assert resp.status_code == 200
    assert b"About This Search Engine" in resp.data


# ── 404 ─────────────────────────────────────────────────────────────────────

def test_404_page(flask_client_with_index):
    resp = flask_client_with_index.get("/nonexistent")
    assert resp.status_code == 404


# ── Page parameter edge cases ──────────────────────────────────────────────

def test_page_negative(flask_client_with_index):
    resp = flask_client_with_index.get("/search?q=vaccine&page=-1")
    assert resp.status_code == 200
    assert b"Page 1" in resp.data


def test_page_zero(flask_client_with_index):
    resp = flask_client_with_index.get("/search?q=vaccine&page=0")
    assert resp.status_code == 200
    assert b"Page 1" in resp.data


def test_page_string(flask_client_with_index):
    """A page number that is not a number falls back to the first page."""
    resp = flask_client_with_index.get("/search?q=vaccine&page=abc")
    html = resp.data.decode()

    assert resp.status_code == 200
    page, total_pages = reported_page(html)
    assert page == 1
    assert total_pages == 1


def test_page_very_large(flask_client_with_index):
    """A page far past the end lands on the last page, not an empty one."""
    resp = flask_client_with_index.get("/search?q=vaccine&page=99999")
    html = resp.data.decode()

    assert resp.status_code == 200
    page, total_pages = reported_page(html)
    assert page == total_pages
    assert count_result_items(html) == reported_total(html)


def test_page_past_the_end_lands_on_the_last_page_of_a_long_result_set(
        large_flask_client):
    """The same, with enough results for there to be a last page."""
    resp = large_flask_client.get("/search?q=covid&page=99999")
    html = resp.data.decode()

    page, total_pages = reported_page(html)
    assert page == total_pages
    assert total_pages > 1
    assert count_result_items(html) > 0


# ── Sort parameter ─────────────────────────────────────────────────────────

def test_sort_dropdown_rendered(flask_client_with_index):
    """Results page includes the sort dropdown."""
    resp = flask_client_with_index.get("/search?q=vaccine")
    assert b"sort-select" in resp.data
    assert b"Relevance" in resp.data
    assert b"Date (Newest)" in resp.data
    assert b"Date (Oldest)" in resp.data


def test_sort_date_desc(flask_client_with_index):
    """Newest first is the active sort, and the results really are newest first."""
    resp = flask_client_with_index.get("/search?q=vaccine&sort=date_desc")
    html = resp.data.decode()

    assert resp.status_code == 200
    assert '<option value="date_desc" selected>' in html

    dates = result_dates(html)
    assert dates, "no results were rendered"
    assert dates == sorted(dates, reverse=True)


def test_sort_date_asc(flask_client_with_index):
    """Oldest first is the active sort, and the results really are oldest first."""
    resp = flask_client_with_index.get("/search?q=vaccine&sort=date_asc")
    html = resp.data.decode()

    assert resp.status_code == 200
    assert '<option value="date_asc" selected>' in html

    dates = result_dates(html)
    assert dates, "no results were rendered"
    assert dates == sorted(dates)


# ── Filter parameters ────────────────────────────────────────────────────

def test_date_range_filter(flask_client_with_index):
    """The date filter narrows the result set and is shown as active."""
    resp = flask_client_with_index.get(
        "/search?q=vaccine&date_from=2020-01-01&date_to=2021-12-31"
    )
    html = resp.data.decode()

    assert resp.status_code == 200
    # Both matching papers fall inside the window, so nothing is dropped.
    assert reported_total(html) == 2
    assert b"Date: 2020-01-01 to 2021-12-31" in resp.data


def test_date_range_filter_actually_excludes_papers(flask_client_with_index):
    """A narrower window returns fewer results than the unfiltered search."""
    wide = flask_client_with_index.get("/search?q=vaccine")
    narrow = flask_client_with_index.get(
        "/search?q=vaccine&date_from=2021-01-01&date_to=2021-01-31"
    )

    assert reported_total(narrow.data.decode()) < reported_total(wide.data.decode())


def test_journal_filter(flask_client_with_index):
    """The journal filter keeps only the papers from that journal."""
    resp = flask_client_with_index.get("/search?q=vaccine&journal=Lancet")
    html = resp.data.decode()

    assert resp.status_code == 200
    assert reported_total(html) == 1
    assert result_journals(html) == ["Lancet"]


def test_journal_filter_actually_excludes_papers(flask_client_with_index):
    """Without the filter the same query returns the other journals too."""
    unfiltered = flask_client_with_index.get("/search?q=vaccine")
    filtered = flask_client_with_index.get("/search?q=vaccine&journal=Lancet")

    assert reported_total(filtered.data.decode()) < reported_total(
        unfiltered.data.decode()
    )


def test_filter_sidebar_rendered(flask_client_with_index):
    """Results page includes the filter sidebar elements."""
    resp = flask_client_with_index.get("/search?q=vaccine")
    assert b"filter-sidebar" in resp.data
    assert b"Date Range" in resp.data
    assert b"filter-apply-btn" in resp.data


def test_active_filter_shown(flask_client_with_index):
    """When a journal filter is active, the active-filters bar names it."""
    resp = flask_client_with_index.get("/search?q=vaccine&journal=Lancet")
    html = resp.data.decode()

    assert b"active-filters" in resp.data
    # The journal appears as a labelled filter tag, not just somewhere
    # on the page.
    assert "Journal: Lancet" in html
    # And the matching facet is marked as the active one.
    assert 'class="facet-item facet-active"' in html


def test_no_active_filter_bar_without_a_filter(flask_client_with_index):
    """The filter bar is not shown when no filter is active."""
    resp = flask_client_with_index.get("/search?q=vaccine")

    assert b"active-filters" not in resp.data


# ── Results per page ──────────────────────────────────────────────────────

def test_per_page_selector_rendered(flask_client_with_index):
    """Results page includes the per-page dropdown."""
    resp = flask_client_with_index.get("/search?q=vaccine")
    assert b"per-page-select" in resp.data
    assert b"Show:" in resp.data


def test_per_page_default(flask_client_with_index):
    """Default per_page is 10."""
    resp = flask_client_with_index.get("/search?q=vaccine")
    html = resp.data.decode()

    assert resp.status_code == 200
    assert '<option value="10" selected>' in html


def test_per_page_25(flask_client_with_index):
    """per_page=25 is accepted and is the active page size."""
    resp = flask_client_with_index.get("/search?q=vaccine&per_page=25")
    html = resp.data.decode()

    assert resp.status_code == 200
    assert '<option value="25" selected>' in html


def test_per_page_25_renders_25_results(large_flask_client):
    """The requested page size decides how many results are rendered."""
    resp = large_flask_client.get("/search?q=covid&per_page=25")
    html = resp.data.decode()

    assert count_result_items(html) == 25


def test_per_page_invalid_falls_back(flask_client_with_index):
    """An unsupported per_page falls back to 10."""
    resp = flask_client_with_index.get("/search?q=vaccine&per_page=99")
    html = resp.data.decode()

    assert resp.status_code == 200
    assert '<option value="10" selected>' in html


def test_per_page_invalid_falls_back_to_ten_results(large_flask_client):
    """The fallback is a real page size, not just a label."""
    resp = large_flask_client.get("/search?q=covid&per_page=99")
    html = resp.data.decode()

    assert count_result_items(html) == 10


# ── Numbered pagination ──────────────────────────────────────────────────

def test_pagination_nav_is_hidden_when_everything_fits_on_one_page(
        flask_client_with_index):
    """One page of results needs no pagination controls."""
    resp = flask_client_with_index.get("/search?q=vaccine")
    html = resp.data.decode()

    assert reported_page(html) == (1, 1)
    assert b'class="pagination"' not in resp.data


def test_pagination_nav_is_rendered_when_the_results_span_several_pages(
        large_flask_client):
    """Several pages of results get the numbered navigation."""
    resp = large_flask_client.get("/search?q=covid")

    assert resp.status_code == 200
    assert b'class="pagination"' in resp.data
    assert b"page-num" in resp.data
    assert b"page-next" in resp.data


def test_pagination_nav_offers_the_expected_number_of_pages(
        large_flask_client):
    """The navigation counts the pages the summary line promises."""
    resp = large_flask_client.get("/search?q=covid")
    html = resp.data.decode()

    _, total_pages = reported_page(html)
    assert total_pages > 1
    # The last page is always reachable from the navigation.
    assert ('page=%d' % total_pages) in html


def test_per_page_preserved_in_sort_url(flask_client_with_index):
    """per_page parameter is included in the sort dropdown URL."""
    resp = flask_client_with_index.get("/search?q=vaccine&per_page=25")
    assert b"per_page=25" in resp.data


# ── Search response time ─────────────────────────────────────────────────

def test_search_time_displayed(flask_client_with_index):
    """Results page shows the search response time in seconds."""
    resp = flask_client_with_index.get("/search?q=vaccine")
    assert b"seconds" in resp.data


def test_search_time_is_numeric(flask_client_with_index):
    """The displayed search time is a valid number."""
    import re
    resp = flask_client_with_index.get("/search?q=vaccine")
    html = resp.data.decode()
    match = re.search(r'in (\d+\.\d+) seconds', html)
    assert match is not None
    assert float(match.group(1)) >= 0

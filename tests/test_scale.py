"""
test_scale.py
Tests that need an index too large to fit on a single page.

The eight-document fixture in ``conftest.py`` cannot show a pagination
defect. Every result fits on one page, so the number of pages and the
number of results are always trivially equal, the retrieval cap is never
reached, and a page that renders empty is impossible. These tests use a
several-hundred-document index instead, so paging, the page count and the
retrieval cap are all exercised for real.
"""

import math

import pytest

import searcher as searcher_module

# Every document in the large fixture mentions this term.
QUERY = "covid"

PAGE_SIZES = (10, 25, 50)


# ---------------------------------------------------------------------------
# The fixture itself
# ---------------------------------------------------------------------------

def index_size(searcher):
    """The number of documents in the searcher's index."""
    return searcher.get_index_stats()["total_documents"]


def test_the_large_fixture_really_holds_hundreds_of_documents(large_searcher):
    """Guard the rest of this module.

    If de-duplication silently collapsed rows, every assertion below
    would still pass while testing nothing.
    """
    assert index_size(large_searcher) > 500


# ---------------------------------------------------------------------------
# Every page the header counts has to contain results
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("results_per_page", PAGE_SIZES)
def test_every_page_the_header_counts_contains_results(
        large_searcher, results_per_page):
    """No page between the first and the last may render empty.

    This is the regression test for the defect where the header counted
    every match but only the first few pages could actually be served, so
    the pages in between came back empty.
    """
    first = large_searcher.search(QUERY, results_per_page=results_per_page)
    total_pages = first["total_pages"]

    assert total_pages > 1, "the large fixture must span more than one page"

    for page in range(1, total_pages + 1):
        result = large_searcher.search(
            QUERY, page=page, results_per_page=results_per_page
        )
        assert result["results"], f"page {page} of {total_pages} was empty"


@pytest.mark.parametrize("results_per_page", PAGE_SIZES)
def test_paging_visits_every_match_exactly_once(
        large_searcher, results_per_page):
    """The pages together cover every match, with nothing repeated.

    A page that overlapped its neighbour would show a document twice and
    hide another one.
    """
    first = large_searcher.search(QUERY, results_per_page=results_per_page)
    total = first["total"]

    seen = []
    for page in range(1, first["total_pages"] + 1):
        result = large_searcher.search(
            QUERY, page=page, results_per_page=results_per_page
        )
        seen.extend(hit["cord_uid"] for hit in result["results"])

    assert len(seen) == total
    assert len(set(seen)) == total


@pytest.mark.parametrize("results_per_page", PAGE_SIZES)
def test_the_last_page_holds_the_remainder(large_searcher, results_per_page):
    """The final page carries whatever is left over after the full pages."""
    first = large_searcher.search(QUERY, results_per_page=results_per_page)
    total = first["total"]
    total_pages = first["total_pages"]

    expected = total - (total_pages - 1) * results_per_page

    last = large_searcher.search(
        QUERY, page=total_pages, results_per_page=results_per_page
    )
    assert len(last["results"]) == expected
    assert 1 <= expected <= results_per_page


# ---------------------------------------------------------------------------
# The result count
# ---------------------------------------------------------------------------

def test_the_reported_total_counts_every_match(large_searcher):
    """The count is the number of matches, not the number of documents pulled in.

    Whoosh retrieves only the documents a page needs. Counting what was
    retrieved instead of what matched would report a different total for
    every page, and would understate the number of results on the first
    page.
    """
    result = large_searcher.search(QUERY, page=1, results_per_page=10)

    assert result["total"] == index_size(large_searcher)
    assert len(result["results"]) == 10


def test_the_reported_total_is_the_same_on_every_page(large_searcher):
    """The result count does not depend on which page was requested."""
    totals = {
        large_searcher.search(QUERY, page=page, results_per_page=10)["total"]
        for page in (1, 2, 5, 20)
    }

    assert totals == {index_size(large_searcher)}


def test_the_total_is_not_affected_by_the_page_size(large_searcher):
    """The count is a property of the query, not of the page size."""
    totals = {
        large_searcher.search(QUERY, results_per_page=size)["total"]
        for size in PAGE_SIZES
    }

    assert totals == {index_size(large_searcher)}


def test_the_result_count_does_not_need_a_full_index_scan(
        large_searcher, monkeypatch):
    """Counting the matches must not walk every matching document.

    ``len(results)`` on a Whoosh result set counts the matches by
    re-scanning the index, which is about a hundred times the work of the
    cheap estimate. This test replaces the length with a function that
    refuses to run: if the count came from ``len()`` the search would
    raise instead of returning a total.
    """
    from whoosh.searching import Results

    def refuse_to_count(self):
        raise AssertionError("the result count used len(results)")

    monkeypatch.setattr(Results, "__len__", refuse_to_count)

    result = large_searcher.search(QUERY, results_per_page=10)

    assert result["total"] == index_size(large_searcher)
    assert len(result["results"]) == 10


# ---------------------------------------------------------------------------
# The page count
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("results_per_page", PAGE_SIZES)
def test_the_page_count_follows_the_result_count(
        large_searcher, results_per_page):
    """The number of pages is the result count divided by the page size."""
    result = large_searcher.search(QUERY, results_per_page=results_per_page)

    assert result["total_pages"] == math.ceil(result["total"] / results_per_page)


def test_a_page_past_the_end_lands_on_the_last_page(large_searcher):
    """Asking for a page that does not exist serves the last page."""
    result = large_searcher.search(QUERY, page=9999, results_per_page=10)

    assert result["page"] == result["total_pages"]
    assert result["results"]


def test_a_deep_page_is_served_rather_than_truncated(large_searcher):
    """A page in the middle of a long result set is served in full."""
    result = large_searcher.search(QUERY, page=30, results_per_page=10)

    assert result["page"] == 30
    assert len(result["results"]) == 10


# ---------------------------------------------------------------------------
# The retrieval cap
# ---------------------------------------------------------------------------

def test_the_cap_truncates_the_page_count_of_a_large_index(
        large_searcher, monkeypatch):
    """When the cap bites, only the reachable pages are counted.

    The index holds more documents than the cap allows to be retrieved, so
    the page count has to stop at the cap instead of promising every page
    of every match.
    """
    monkeypatch.setattr(searcher_module, "MAX_RESULTS", 100)

    result = large_searcher.search(QUERY, results_per_page=10)

    assert result["total"] == index_size(large_searcher)
    assert result["total_pages"] == 10
    assert result["limited"] is True


def test_every_page_inside_the_cap_is_served(large_searcher, monkeypatch):
    """The pages that are counted are the pages that are served."""
    monkeypatch.setattr(searcher_module, "MAX_RESULTS", 100)

    for page in range(1, 11):
        result = large_searcher.search(QUERY, page=page, results_per_page=10)
        assert len(result["results"]) == 10, f"page {page} was empty"


def test_a_page_beyond_the_cap_lands_on_the_last_reachable_page(
        large_searcher, monkeypatch):
    """Asking past the cap serves the last reachable page, not an empty one."""
    monkeypatch.setattr(searcher_module, "MAX_RESULTS", 100)

    result = large_searcher.search(QUERY, page=9999, results_per_page=10)

    assert result["page"] == 10
    assert len(result["results"]) == 10


def test_the_cap_is_not_reported_when_everything_is_reachable(
        large_searcher):
    """The "only the first results can be paged through" note stays hidden."""
    result = large_searcher.search(QUERY, results_per_page=10)

    assert result["limited"] is False


# ---------------------------------------------------------------------------
# Filters keep working at scale
# ---------------------------------------------------------------------------

def test_a_journal_filter_still_splits_the_result_set(large_searcher):
    """The journal filter selects roughly half of the index."""
    unfiltered = large_searcher.search(QUERY, results_per_page=10)
    filtered = large_searcher.search(QUERY, results_per_page=10, journal="Lancet")

    assert filtered["total"] < unfiltered["total"]
    assert filtered["total"] > 0
    assert filtered["journal"] == "Lancet"


def test_a_date_filter_narrows_the_result_set(large_searcher):
    """A date window selects a strict subset of the index."""
    unfiltered = large_searcher.search(QUERY, results_per_page=10)
    filtered = large_searcher.search(
        QUERY, results_per_page=10, date_from="2020-01-01", date_to="2020-06-30"
    )

    assert 0 < filtered["total"] < unfiltered["total"]


def test_the_page_count_still_follows_the_filtered_result_count(large_searcher):
    """Paging a filtered result set uses the filtered count."""
    filtered = large_searcher.search(
        QUERY, results_per_page=10, journal="Nature"
    )

    assert filtered["total_pages"] == math.ceil(
        filtered["total"] / filtered["results_per_page"]
    )
    for page in range(1, filtered["total_pages"] + 1):
        result = large_searcher.search(
            QUERY, page=page, results_per_page=10, journal="Nature"
        )
        assert result["results"], f"filtered page {page} was empty"

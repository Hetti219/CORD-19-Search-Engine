"""
example_searches.py
Example searches for report documentation.

This script runs a set of queries against the search engine and outputs
the results in a format suitable for inclusion in the report. It is not a
test module: it needs a built index, so it lives outside ``tests/``
where pytest would try to collect it.

Run it from the repository root, after the data has been preprocessed
and the index built:

    python src/preprocessor.py
    python src/indexer.py
    python scripts/example_searches.py
"""

import os
import sys

# Allow the script to be run directly from a checkout, where the search
# module lives in src/ rather than on the import path.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from searcher import CORD19Searcher  # noqa: E402  (needs the path above)


INDEX_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "index"
)

# Simple keyword queries.
TEST_QUERIES = [
    "COVID-19 vaccine efficacy",
    "SARS-CoV-2 transmission",
    "coronavirus treatment remdesivir",
    "long COVID symptoms",
    "pandemic lockdown mental health"
]

# Advanced queries (boolean and phrase). These demonstrate the query
# parser's support for complex search operators.
ADVANCED_QUERIES = [
    '"vaccine efficacy" AND pfizer',           # Phrase + Boolean AND: exact phrase combined with keyword
    'vaccine OR immunization',                  # Boolean OR: matches either term
    'treatment NOT hydroxychloroquine',         # Boolean NOT: excludes specific term
    '"asymptomatic transmission"',              # Exact phrase: matches exact word sequence
    'mask AND (efficacy OR effectiveness)'      # Nested boolean: parentheses for precedence
]

QUERY_TYPES = [
    "Phrase + AND",
    "Boolean OR",
    "Boolean NOT",
    "Exact Phrase",
    "Nested Boolean"
]


def run_test_searches(searcher):
    """
    Run example searches and display results for report.

    Args:
        searcher: An open CORD19Searcher.
    """
    # Get index statistics
    stats = searcher.get_index_stats()
    print("=" * 70)
    print("CORD-19 SEARCH ENGINE - TEST RESULTS")
    print("=" * 70)
    print("\nIndex Statistics:")
    print(f"  Total Documents: {stats['total_documents']}")
    print("  Indexed Fields: " + ", ".join(stats['fields']))

    all_queries = TEST_QUERIES + ADVANCED_QUERIES

    print("\n" + "=" * 70)
    print("EXAMPLE SEARCHES FOR REPORT")
    print("=" * 70)
    print("\nThis includes:")
    print("  - Basic keyword searches (5 queries)")
    print("  - Advanced boolean queries: AND, OR, NOT (3 queries)")
    print("  - Phrase searches using quotes (2 queries)")
    print("  - Nested boolean with parentheses (1 query)")
    print("\nAll searches use BM25F ranking across title and abstract fields.")

    for query in all_queries:
        print(f"\n{'─' * 70}")
        print(f"Query: '{query}'")
        print("─" * 70)

        results = searcher.search(query, page=1, results_per_page=5)

        print(f"Total Results: {results['total']}")
        print("\nTop 5 Results:")

        for i, r in enumerate(results['results'], 1):
            title = r['title'][:70]
            print(f"\n  {i}. Title: {title}{'...' if len(r['title']) > 70 else ''}")
            authors = r['authors'][:50]
            print(f"     Authors: {authors}{'...' if len(r['authors']) > 50 else ''}")
            print(f"     Journal: {r['journal']}")
            print(f"     Date: {r['publish_time']}")
            print(f"     BM25 Score: {r['score']:.4f}")

    print("\n" + "=" * 70)
    print("END OF TEST RESULTS")
    print("=" * 70)


def generate_report_table(searcher):
    """
    Generate a markdown table of search results for the report.

    Args:
        searcher: An open CORD19Searcher.
    """
    print("\n## Search Results Table (for Report)\n")
    print("### Basic Keyword Searches\n")
    print("| Query | Total Results | Top Result | BM25 Score |")
    print("|-------|---------------|------------|------------|")

    for query in TEST_QUERIES:
        results = searcher.search(query, page=1, results_per_page=1)
        total = results['total']
        if results['results']:
            top_title = results['results'][0]['title'][:40] + "..."
            top_score = f"{results['results'][0]['score']:.2f}"
        else:
            top_title = "No results"
            top_score = "N/A"
        print(f"| {query} | {total} | {top_title} | {top_score} |")

    print("\n### Advanced Boolean & Phrase Searches\n")
    print("| Query Type | Query | Total Results | BM25 Score |")
    print("|------------|-------|---------------|------------|")

    for qtype, query in zip(QUERY_TYPES, ADVANCED_QUERIES):
        results = searcher.search(query, page=1, results_per_page=1)
        total = results['total']
        if results['results']:
            top_score = f"{results['results'][0]['score']:.2f}"
        else:
            top_score = "N/A"
        print(f"| {qtype} | `{query}` | {total} | {top_score} |")


def main():
    """Run every example search against the index at INDEX_PATH."""
    searcher = CORD19Searcher(INDEX_PATH)
    run_test_searches(searcher)
    print("\n")
    generate_report_table(searcher)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Error: {e}")
        print("\nMake sure you have:")
        print("1. Preprocessed the CORD-19 data (python src/preprocessor.py)")
        print("2. Built the search index (python src/indexer.py)")

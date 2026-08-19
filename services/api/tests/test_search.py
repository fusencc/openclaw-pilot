import pytest

from insightpilot.domain import SearchEngine
from insightpilot.search import (
    BingSearchAdapter,
    GoogleSearchAdapter,
    SearchBlockedError,
    normalize_search_result_url,
)


def test_parses_google_results_and_deduplicates():
    html = """
    <div><a href="https://vendor.example/product"><h3>Vendor Product</h3></a>
      <div class="VwiC3b">Enterprise evidence</div></div>
    <div><a href="https://vendor.example/product"><h3>Duplicate</h3></a></div>
    """
    results = GoogleSearchAdapter().parse(html)
    assert len(results) == 1
    assert results[0].engine == SearchEngine.GOOGLE
    assert results[0].title == "Vendor Product"


def test_parses_bing_results():
    html = """
    <ol><li class="b_algo"><h2><a href="https://example.org/a">Product A</a></h2>
      <div class="b_caption"><p>Pricing and capabilities</p></div></li></ol>
    """
    result = BingSearchAdapter().parse(html)[0]
    assert result.url == "https://example.org/a"
    assert result.snippet == "Pricing and capabilities"


def test_unwraps_bing_tracking_redirects():
    html = """
    <li class="b_algo"><h2><a href="https://www.bing.com/ck/a?u=a1aHR0cHM6Ly92ZW5kb3IuZXhhbXBsZS9wcm9kdWN0">
      Vendor Product</a></h2></li>
    """
    result = BingSearchAdapter().parse(html)[0]
    assert result.url == "https://vendor.example/product"


def test_unwraps_absolute_google_tracking_redirects():
    raw = "https://www.google.com/url?q=https%3A%2F%2Fvendor.example%2Fpricing&sa=U"
    assert normalize_search_result_url(SearchEngine.GOOGLE, raw) == "https://vendor.example/pricing"


@pytest.mark.parametrize("adapter", [GoogleSearchAdapter(), BingSearchAdapter()])
def test_detects_verification_pages(adapter):
    with pytest.raises(SearchBlockedError):
        adapter.parse("<html>Verify you are human</html>")

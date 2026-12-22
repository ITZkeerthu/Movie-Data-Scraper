from src.services import scraper

HTML = """
<html><body><p>Intro paragraph.</p>
<table class="infobox"><tr><td>
<img src="//upload.wikimedia.org/poster.jpg"/>
<img src="/static/still.png"/>
</td></tr></table>
<h2 id="Plot">Plot</h2><p>The plot text.</p></body></html>
"""


def test_poster_url_protocol_relative():
    assert scraper.parse_poster_url(HTML) == "https://upload.wikimedia.org/poster.jpg"


def test_film_image_uses_second_image_and_resolves_relative():
    assert scraper.parse_film_image_url(HTML) == "https://en.wikipedia.org/static/still.png"


def test_single_image_falls_back_to_first():
    html = '<table class="infobox"><img src="https://x.org/a.jpg"></table>'
    assert scraper.parse_film_image_url(html) == "https://x.org/a.jpg"


def test_no_infobox_or_missing_src_returns_none():
    assert scraper.parse_poster_url("<p>hi</p>") is None
    assert scraper.parse_poster_url('<table class="infobox"><img></table>') is None
    assert scraper.parse_film_image_url('<table class="infobox"><img></table>') is None


def test_synopsis_prefers_plot_section_then_first_paragraph():
    assert scraper.parse_synopsis(HTML) == "The plot text."
    assert scraper.parse_synopsis("<p>Only para</p>") == "Only para"
    assert scraper.parse_synopsis("<div></div>") is None


def test_page_title_is_url_quoted(monkeypatch):
    seen = {}

    class C:
        def get(self, url):
            seen["url"] = url
            class R: text = "x"
            return R()

    monkeypatch.setattr(scraper, "get_client", lambda: C())
    scraper.fetch_wikipedia_page("Amélie & Co", 2001)
    assert seen["url"] == "https://en.wikipedia.org/wiki/Am%C3%A9lie_%26_Co_(2001_film)"


def _status_error(code):
    import httpx
    req = httpx.Request("GET", "https://en.wikipedia.org/wiki/x")
    return httpx.HTTPStatusError("err", request=req, response=httpx.Response(code, request=req))


def _client_returning(seen, responses):
    class C:
        def get(self, url):
            seen.append(url)
            r = responses[len(seen) - 1]
            if isinstance(r, Exception):
                raise r
            class R: text = r
            return R()
    return C()


def test_falls_back_to_plain_film_page_on_404(monkeypatch):
    seen = []
    monkeypatch.setattr(scraper, "get_client", lambda: _client_returning(seen, [_status_error(404), "<p>ok</p>"]))
    assert scraper.fetch_wikipedia_page("Heat", 1995) == "<p>ok</p>"
    assert seen[0].endswith("Heat_(1995_film)")
    assert seen[1].endswith("Heat_(film)")


def test_404_on_every_candidate_is_raised(monkeypatch):
    import httpx
    import pytest
    seen = []
    monkeypatch.setattr(scraper, "get_client", lambda: _client_returning(seen, [_status_error(404)] * 2))
    with pytest.raises(httpx.HTTPStatusError):
        scraper.fetch_wikipedia_page("Nope", 1900)
    assert len(seen) == 2


def test_non_404_error_does_not_fall_back(monkeypatch):
    import httpx
    import pytest
    seen = []
    monkeypatch.setattr(scraper, "get_client", lambda: _client_returning(seen, [_status_error(403)]))
    with pytest.raises(httpx.HTTPStatusError):
        scraper.fetch_wikipedia_page("Heat", 1995)
    assert len(seen) == 1


def test_page_fetch_retries_as_many_times_as_retry_count_setting(monkeypatch):
    import importlib
    import httpx
    from src.config.settings import settings

    calls = []

    class FailingClient:
        def get(self, url):
            calls.append(url)
            raise httpx.ConnectError("down")

    monkeypatch.setattr(settings, "RETRY_COUNT", 5)
    monkeypatch.setattr("time.sleep", lambda s: None)
    try:
        reloaded = importlib.reload(scraper)  # the decorator reads the setting at import time
        monkeypatch.setattr(reloaded, "get_client", lambda: FailingClient())
        try:
            reloaded._fetch_page("Some_Page")
        except httpx.ConnectError:
            pass
        assert len(calls) == 5
    finally:
        monkeypatch.undo()
        importlib.reload(scraper)

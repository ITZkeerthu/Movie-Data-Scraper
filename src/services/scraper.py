import re
from typing import Optional
from urllib.parse import quote
import httpx
from bs4 import BeautifulSoup
from ..config.settings import settings
from ..utils.http_client import get_client
from ..utils.retry import exponential_backoff, is_transient_error

WIKIPEDIA_BASE_URL = "https://en.wikipedia.org/wiki/"


def _page_title_candidates(title: str, year: int) -> list:
    """Wikipedia titles to try, most specific first.

    Many films only have the plain "Title (film)" page when no other film shares
    the name, so it is used as a fallback to "Title (year film)".
    """
    base = title.strip().replace(" ", "_")
    return [f"{base}_({year}_film)", f"{base}_(film)"]


@exponential_backoff(max_attempts=settings.RETRY_COUNT, should_retry=is_transient_error)
def _fetch_page(page_title: str) -> str:
    url = WIKIPEDIA_BASE_URL + quote(page_title, safe="_()")
    return get_client().get(url).text


def fetch_wikipedia_page(title: str, year: int) -> str:
    """Fetch the HTML of a film's Wikipedia page.

    Falls back to the "Title_(film)" page when "Title_(year_film)" is a 404.
    Any other error, or a 404 on the last candidate, is raised to the caller.
    """
    candidates = _page_title_candidates(title, year)
    for page_title in candidates[:-1]:
        try:
            return _fetch_page(page_title)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 404:
                raise
    return _fetch_page(candidates[-1])


def _absolute_url(src: Optional[str]) -> Optional[str]:
    """Normalise an <img> src to an absolute https URL (None if unusable)."""
    if not src:
        return None
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("/"):
        return "https://en.wikipedia.org" + src
    if src.startswith(("http://", "https://")):
        return src
    return None


def _infobox_image_urls(html: str) -> list:
    soup = BeautifulSoup(html, "html.parser")
    infobox = soup.find("table", class_="infobox")
    if not infobox:
        return []
    urls = (_absolute_url(img.get("src")) for img in infobox.find_all("img"))
    return [u for u in urls if u]


def parse_poster_url(html: str) -> Optional[str]:
    urls = _infobox_image_urls(html)
    return urls[0] if urls else None


def parse_synopsis(html: str) -> Optional[str]:
    soup = BeautifulSoup(html, "html.parser")
    # Try to find the plot section
    plot_header = soup.find(id=re.compile("plot", re.I))
    if plot_header:
        plot_section = plot_header.find_next("p")
        if plot_section:
            return plot_section.get_text(strip=True)
    # Fallback: first paragraph
    first_p = soup.find("p")
    if first_p:
        return first_p.get_text(strip=True)
    return None


def parse_film_image_url(html: str) -> Optional[str]:
    urls = _infobox_image_urls(html)
    if len(urls) > 1:
        return urls[1]
    return urls[0] if urls else None

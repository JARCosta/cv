"""Fetch and clean a public job posting URL with LinkedIn guest API and Playwright fallback."""

from __future__ import annotations

import re
import ssl
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx
import truststore
from bs4 import BeautifulSoup

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

LINKEDIN_JOB_RE = re.compile(r"linkedin\.com/jobs/(?:view|collections/[^/]+)/(?:[^/?]*-)?(\d+)")
AUTH_WALL_MARKERS = (
    "sign in to view",
    "join linkedin",
    "authwall",
    "please enable javascript",
)
BOILERPLATE_PREFIXES = (
    "linkedin respects your privacy",
    "linkedin and 3rd parties use essential",
    "select accept to consent",
    "cookie policy",
    "user agreement",
    "privacy policy",
    "agree & join linkedin",
    "by clicking continue to join or sign in",
    "skip to main content",
)


class FetchError(RuntimeError):
    """Raised when a job posting cannot be fetched or contains no usable text."""


@dataclass(frozen=True)
class FetchedJob:
    source_url: str
    post_id: str
    text: str


def validate_http_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise FetchError(f"Invalid URL (must be http/https): {url}")
    return url.strip()


def _clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        lowered = line.lower()
        if any(lowered.startswith(prefix) for prefix in BOILERPLATE_PREFIXES):
            continue
        lines.append(line)
    return "\n".join(lines)


def _looks_blocked(text: str) -> bool:
    lowered = text.lower()
    if len(text) < 250:
        return True
    return any(marker in lowered for marker in AUTH_WALL_MARKERS) and len(text) < 1200


def _make_client(timeout: float) -> httpx.Client:
    ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    return httpx.Client(headers=DEFAULT_HEADERS, follow_redirects=True, timeout=timeout, verify=ctx)


def _fetch_linkedin_guest(job_id: str, timeout: float = 20.0) -> str | None:
    guest_url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
    try:
        with _make_client(timeout) as client:
            resp = client.get(guest_url)
    except httpx.HTTPError:
        return None
    if resp.status_code != 200:
        return None
    cleaned = _clean_html(resp.text)
    return None if _looks_blocked(cleaned) else cleaned


def _fetch_http(url: str, timeout: float = 20.0) -> str | None:
    try:
        with _make_client(timeout) as client:
            resp = client.get(url)
    except httpx.HTTPError:
        return None
    if resp.status_code != 200:
        return None
    cleaned = _clean_html(resp.text)
    return None if _looks_blocked(cleaned) else cleaned


def _fetch_playwright(url: str, timeout_ms: int = 25000) -> str | None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(user_agent=DEFAULT_HEADERS["User-Agent"])
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(2000)
            text = page.inner_text("body")
        finally:
            browser.close()

    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return None if _looks_blocked(cleaned) else cleaned


def fetch_job_posting(url: str) -> FetchedJob:
    """Fetch a public job posting URL using HTTP/guest API first, then Playwright."""
    clean_url = validate_http_url(url)
    li_match = LINKEDIN_JOB_RE.search(clean_url)
    post_id = li_match.group(1) if li_match else re.sub(r"[^a-z0-9]+", "-", clean_url.lower()).strip("-")[:48]

    if li_match:
        text = _fetch_linkedin_guest(li_match.group(1))
        if text:
            return FetchedJob(source_url=clean_url, post_id=post_id, text=text)

    text = _fetch_http(clean_url)
    if text:
        return FetchedJob(source_url=clean_url, post_id=post_id, text=text)

    text = _fetch_playwright(clean_url)
    if text:
        return FetchedJob(source_url=clean_url, post_id=post_id, text=text)

    raise FetchError(
        "Could not fetch usable job text (site may require login or JS rendering). "
        "Install optional playwright (`pip install playwright && playwright install chromium`) "
        "or save the job description to a file and pass `--file <path>`."
    )


def extract_post_id(url: str) -> str:
    clean_url = validate_http_url(url)
    li_match = LINKEDIN_JOB_RE.search(clean_url)
    return li_match.group(1) if li_match else re.sub(r"[^a-z0-9]+", "-", clean_url.lower()).strip("-")[:48]


def load_or_fetch_job(url: str, posts_dir: Path) -> tuple[FetchedJob, Path]:
    """Return a cached post from <posts_dir>/<post_id>.md, otherwise fetch and save."""
    clean_url = validate_http_url(url)
    post_id = extract_post_id(clean_url)
    cached = posts_dir / f"{post_id}.md"
    if cached.is_file():
        raw = cached.read_text(encoding="utf-8")
        body = raw.split("\n\n", 1)[1] if raw.startswith("Source:") and "\n\n" in raw else raw
        return FetchedJob(source_url=clean_url, post_id=post_id, text=body.strip()), cached

    fetched = fetch_job_posting(clean_url)
    saved = save_post(posts_dir, fetched.post_id, fetched.source_url, fetched.text)
    return fetched, saved


def save_post(posts_dir: Path, post_id: str, source_url: str, text: str) -> Path:
    """Persist fetched job text under <posts_dir>/<post_id>.md."""
    posts_dir.mkdir(parents=True, exist_ok=True)
    out_path = posts_dir / f"{post_id}.md"
    out_path.write_text(f"Source: {source_url}\n\n{text}\n", encoding="utf-8")
    return out_path

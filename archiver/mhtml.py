"""Build self-contained MHTML archives from URLs."""

from __future__ import annotations

import email.encoders
import email.generator
import email.mime.base
import email.mime.multipart
import email.mime.text
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import bs4
import requests

_CSS_URL = re.compile(r"""url\(\s*['"]?([^'"\)\s]+)['"]?\s*\)""", re.I)


def _absolute(url: str, base: str) -> str:
    if url.startswith("//"):
        return f"{urlparse(base).scheme or 'https'}:{url}"
    return urljoin(base, url)


def _fetch(session: requests.Session, url: str) -> tuple[bytes, str] | None:
    try:
        r = session.get(url, timeout=15)
        r.raise_for_status()
        ct = r.headers.get("Content-Type", "application/octet-stream").split(";")[0].strip()
        return r.content, ct
    except Exception:
        return None


def _make_part(content: bytes, content_type: str, url: str) -> email.mime.base.MIMEBase:
    maintype, _, subtype = content_type.partition("/")
    subtype = subtype.split(";")[0].strip() or "octet-stream"

    if maintype == "text":
        part = email.mime.text.MIMEText(content.decode("utf-8", errors="replace"), subtype, "utf-8")
    else:
        part = email.mime.base.MIMEBase(maintype, subtype)
        part.set_payload(content)
        email.encoders.encode_base64(part)

    part["Content-Location"] = url
    return part


def _collect(html: bytes, base_url: str, session: requests.Session, embed_fonts: bool = False) -> dict[str, tuple[bytes, str]]:
    """Return {url: (content, content_type)} for all embeddable resources referenced by the HTML."""
    soup = bs4.BeautifulSoup(html, "html.parser")
    queue: list[str] = []

    for tag in soup.find_all("img", src=True):
        queue.append(_absolute(tag["src"], base_url))

    for tag in soup.find_all("link", href=True):
        rel = tag.get("rel", [])
        if "stylesheet" in (rel if isinstance(rel, list) else rel.split()):
            queue.append(_absolute(tag["href"], base_url))

    for tag in soup.find_all("script", src=True):
        queue.append(_absolute(tag["src"], base_url))

    resources: dict[str, tuple[bytes, str]] = {}

    for url in queue:
        if url in resources:
            continue
        result = _fetch(session, url)
        if result is None:
            continue
        content, ct = result
        resources[url] = (content, ct)

        # Recurse into CSS to embed url() references (background images, fonts, etc.)
        if "css" in ct:
            for m in _CSS_URL.finditer(content.decode("utf-8", errors="replace")):
                ref = m.group(1)
                if ref.startswith("data:"):
                    continue
                abs_ref = _absolute(ref, url)
                if abs_ref not in resources:
                    sub = _fetch(session, abs_ref)
                    if sub:
                        sub_content, sub_ct = sub
                        if not embed_fonts and sub_ct.startswith("font/"):
                            continue
                        resources[abs_ref] = (sub_content, sub_ct)

    return resources


def save_mhtml(url: str, output: str | Path, *, embed_fonts: bool = False) -> None:
    session = requests.Session()
    session.headers["User-Agent"] = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )

    r = session.get(url, timeout=15)
    r.raise_for_status()
    html = r.content

    resources = _collect(html, url, session, embed_fonts=embed_fonts)

    msg = email.mime.multipart.MIMEMultipart("related", type="text/html")
    msg["From"] = "<Saved by newsletter-archiver>"
    msg["Snapshot-Content-Location"] = url

    # HTML must be the first part so browsers can find the root document
    html_part = email.mime.text.MIMEText(html.decode("utf-8", errors="replace"), "html", "utf-8")
    html_part["Content-Location"] = url
    msg.attach(html_part)

    for res_url, (content, ct) in resources.items():
        msg.attach(_make_part(content, ct, res_url))

    with open(output, "w", encoding="utf-8") as f:
        email.generator.Generator(f, mangle_from_=False).flatten(msg)

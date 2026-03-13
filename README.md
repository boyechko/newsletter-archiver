# newsletter-archiver

Archives newsletters to self-contained [MHTML](https://en.wikipedia.org/wiki/MHTML) files. Built for MailChimp campaign archive URLs, but works with any publicly accessible HTML page.

## Usage

```bash
# Save to a filename derived from the URL slug
uv run main.py https://mailchi.mp/example/my-newsletter

# Save to a specific file
uv run main.py https://mailchi.mp/example/my-newsletter archive.mhtml
```

Or use the library directly:

```python
from archiver import save_mhtml

save_mhtml("https://mailchi.mp/example/my-newsletter", "archive.mhtml")
```

## How it works

Fetches the HTML, then recursively collects all referenced resources — images, stylesheets, fonts, scripts — and bundles them into a single `.mhtml` file. The HTML is stored unmodified; resources are embedded as base64 MIME parts with their original URLs as `Content-Location` headers, so browsers can resolve them without any network requests.

## Requirements

Python 3.14+, [uv](https://docs.astral.sh/uv/)

```bash
uv sync
```

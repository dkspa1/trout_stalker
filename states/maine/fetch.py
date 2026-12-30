"""Download Maine IFW's stocking report and keep only the freshest copy.

maine.gov serves the same PDF from several hostnames, and they return
different snapshots (on 2026-12-01 www.maine.gov was six months stale while
www1.maine.gov was current). So we pull every hostname, read the run date
printed in each copy's footer, and keep the newest. We never accept a copy
older than the last one we processed.
"""

from __future__ import annotations

import io
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime

import pdfplumber
import requests

REPORT_PATH = "/ifw/docs/current_stocking_report.pdf"
HOSTS = [
    "www1.maine.gov",
    "www11.maine.gov",
    "www3.maine.gov",
    "www.maine.gov",
    "maine.gov",
]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 trout_stalker"
    ),
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}

# Footer line, e.g. "Page 2 of 47 Preliminary Stocking Receipt Data - This data
# is correct to the best of our 11/30/2026". Older layouts put the date right
# after the page count. Match the first date on the footer line either way.
FOOTER_RE = re.compile(r"Page\s+\d+\s+of\s+(\d+)\b[^\n]*?(\d{1,2}/\d{1,2}/\d{4})")


@dataclass
class Copy:
    host: str
    url: str
    ok: bool
    status: int | None = None
    error: str | None = None
    run_date: date | None = None
    pages: int | None = None
    size: int = 0
    content: bytes = field(default=b"", repr=False)

    def summary(self) -> dict:
        return {
            "host": self.host,
            "ok": self.ok,
            "status": self.status,
            "error": self.error,
            "run_date": self.run_date.isoformat() if self.run_date else None,
            "pages": self.pages,
            "bytes": self.size,
        }


def read_footer(content: bytes) -> tuple[date | None, int | None]:
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages[:3]:
            text = page.extract_text() or ""
            m = FOOTER_RE.search(text)
            if m:
                pages = int(m.group(1))
                run = datetime.strptime(m.group(2), "%m/%d/%Y").date()
                return run, pages
        return None, len(pdf.pages)


def fetch_host(host: str) -> Copy:
    url = f"https://{host}{REPORT_PATH}"
    last_err = None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            if r.status_code != 200:
                last_err = f"HTTP {r.status_code}"
                if r.status_code in (403, 404):
                    return Copy(host, url, False, r.status_code, last_err)
            elif not r.content.startswith(b"%PDF"):
                return Copy(host, url, False, 200, "not a PDF (blocked or error page)")
            else:
                run, pages = read_footer(r.content)
                return Copy(host, url, True, 200, None, run, pages, len(r.content), r.content)
        except Exception as e:  # network errors, bad PDFs
            last_err = f"{type(e).__name__}: {e}"
        time.sleep(3 * (attempt + 1))
    return Copy(host, url, False, None, last_err)


def freshest(copies: list[Copy]) -> Copy | None:
    good = [c for c in copies if c.ok and c.run_date]
    if not good:
        return None
    # Newest run date wins; ties go to more pages, then bigger file.
    return max(good, key=lambda c: (c.run_date, c.pages or 0, c.size))


def fetch_all() -> list[Copy]:
    return [fetch_host(h) for h in HOSTS]

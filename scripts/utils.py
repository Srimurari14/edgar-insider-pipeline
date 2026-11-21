# utils.py
import time
import urllib.error
import urllib.request

from scripts.config import HEADERS

_opener = urllib.request.build_opener()
_opener.addheaders = [("User-Agent", HEADERS["User-Agent"])]

MAX_RETRIES = 5
BACKOFF_BASE = 2


def get(url):
    last_err = None
    for attempt in range(MAX_RETRIES):
        try:
            with _opener.open(url, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            # 4xx (403/404) = no data for this day (weekend/holiday/missing).
            # Authoritative, do not retry, re-raise so the caller skips it.
            if 400 <= e.code < 500:
                print(f"HTTP {e.code} for {url}")
                raise
            # 5xx (500/503) = server busy or temporarily down. Transient, retry.
            last_err = e
            wait = BACKOFF_BASE ** attempt
            print(f"HTTP {e.code} for {url} (attempt {attempt + 1}/{MAX_RETRIES}). Retrying in {wait}s")
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            # Timeout, connection reset, DNS blip. Transient, retry.
            last_err = e
            wait = BACKOFF_BASE ** attempt
            print(f"Transient error for {url} (attempt {attempt + 1}/{MAX_RETRIES}): {e}. Retrying in {wait}s")
            time.sleep(wait)
    print(f"Giving up on {url} after {MAX_RETRIES} attempts")
    raise last_err


def find_text(node, path):
    el = node.find(path)
    return el.text.strip() if el is not None and el.text else None


def to_bool(v):
    return v in ("1", "true")

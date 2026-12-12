#!/usr/bin/env python3
"""Crawl a locally served documentation site and verify it works under its base path.

Usage: verify_served_site.py http://127.0.0.1:8787 /encrypted-fuzzy-search/ https://wearelunatic.com/encrypted-fuzzy-search/

Checks, using only the standard library:
- every page, stylesheet, script, image and search-index request reachable from the start page returns 200;
- no reference escapes the base path;
- each HTML page declares a canonical URL under the published site URL;
- the base path without a trailing slash redirects to it, and unknown pages return 404;
- the search index is served and not empty.
"""

import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def fetch(url):
    try:
        with OPENER.open(url, timeout=20) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, b""


def main(origin, base, site_url):
    errors = []
    base = "/" + base.strip("/") + "/"
    start = origin + base
    queue, seen = [start], set()
    while queue:
        url = queue.pop()
        if url in seen:
            continue
        seen.add(url)
        status, headers, body = fetch(url)
        if status in (301, 302, 307, 308):
            target = urllib.parse.urljoin(url, headers.get("location", ""))
            errors.append(f"unexpected redirect {url} -> {target}")
            continue
        if status != 200:
            errors.append(f"{status} {url}")
            continue
        if "text/html" not in headers.get("content-type", ""):
            continue
        html = body.decode("utf-8", "replace")
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        if not canonical or not canonical.group(1).startswith(site_url):
            errors.append(f"missing or wrong canonical URL on {url}")
        for ref in re.findall(r'(?:href|src)="([^"]+)"', html):
            if ref.startswith(("mailto:", "data:", "javascript:", "#")):
                continue
            target = urllib.parse.urljoin(url, ref).split("#")[0].split("?")[0]
            parsed = urllib.parse.urlparse(target)
            if parsed.netloc != urllib.parse.urlparse(origin).netloc:
                continue
            if not parsed.path.startswith(base):
                errors.append(f"reference escapes base path on {url}: {ref}")
                continue
            queue.append(target)

    status, headers, _ = fetch(origin + base.rstrip("/"))
    if status not in (301, 302, 307, 308) or not headers.get("location", "").endswith(base):
        errors.append(f"base path without trailing slash should redirect to {base}, got {status}")
    status, _, _ = fetch(origin + base + "no-such-page-for-verification/")
    if status != 404:
        errors.append(f"unknown page should return 404, got {status}")
    status, _, body = fetch(origin + base + "search/search_index.json")
    if status != 200 or not json.loads(body).get("docs"):
        errors.append("search index missing or empty")

    print(f"checked {len(seen)} URLs under {start}")
    for error in errors:
        print(f"ERROR: {error}")
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))

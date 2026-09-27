#!/usr/bin/env python3
"""
web_scraper.py — A general-purpose website scraper that stores extracted
data into a SQLite database.

USAGE
-----
Follow same-domain links (default: up to 20 pages, depth 1):
    python web_scraper.py https://example.com

Scrape only the starting page:
    python web_scraper.py https://example.com --single-page

Increase the crawl limits:
    python web_scraper.py https://example.com --max-pages 50 --max-depth 2

Extract specific fields with CSS selectors (e.g. for a product listing site):
    python web_scraper.py https://example.com/products --crawl \
        --field name=".product-title" \
        --field price=".price" \
        --field image="img::attr(src)"

Custom database file:
    python web_scraper.py https://example.com --db mydata.db

WHAT GETS STORED
-----------------
- pages table: url, title, meta_description, status_code, fetched_at, raw_text
- links table: source_url, target_url, link_text
- images table: source_url, image_url, alt_text
- custom_fields table: url, field_name, field_value  (only if --field used)

NOTES
-----
- Respects robots.txt by default (disable with --ignore-robots).
- Honors robots.txt crawl delays; --delay sets a minimum delay between requests.
- Re-running on the same DB skips URLs already scraped (unless --force).
"""

import argparse
import sqlite3
import sys
import time
import urllib.robotparser
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = "Mozilla/5.0 (compatible; SimpleResearchBot/1.0; +https://example.com/bot)"


# --------------------------------------------------------------------------
# Database setup
# --------------------------------------------------------------------------

def init_db(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS pages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT UNIQUE NOT NULL,
        title TEXT,
        meta_description TEXT,
        status_code INTEGER,
        fetched_at TEXT,
        raw_text TEXT
    );

    CREATE TABLE IF NOT EXISTS links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_url TEXT NOT NULL,
        target_url TEXT NOT NULL,
        link_text TEXT
    );

    CREATE TABLE IF NOT EXISTS images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_url TEXT NOT NULL,
        image_url TEXT NOT NULL,
        alt_text TEXT
    );

    CREATE TABLE IF NOT EXISTS custom_fields (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT NOT NULL,
        field_name TEXT NOT NULL,
        field_value TEXT
    );

    CREATE INDEX IF NOT EXISTS idx_pages_url ON pages(url);
    CREATE INDEX IF NOT EXISTS idx_links_source ON links(source_url);
    CREATE INDEX IF NOT EXISTS idx_custom_url ON custom_fields(url);
    """)
    conn.commit()
    return conn


def already_scraped(conn, url):
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pages WHERE url = ?", (url,))
    return cur.fetchone() is not None


# --------------------------------------------------------------------------
# robots.txt handling
# --------------------------------------------------------------------------

class RobotsChecker:
    def __init__(self, base_url, ignore=False):
        self.ignore = ignore
        self.parser = None
        if not ignore:
            try:
                parsed = urlparse(base_url)
                robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
                self.parser = urllib.robotparser.RobotFileParser()
                self.parser.set_url(robots_url)
                response = requests.get(
                    robots_url,
                    headers={"User-Agent": USER_AGENT},
                    timeout=15,
                )
                if 200 <= response.status_code < 300:
                    self.parser.parse(response.text.splitlines())
                elif 400 <= response.status_code < 500:
                    self.parser = None
                else:
                    self.parser.disallow_all = True
            except requests.RequestException:
                self.parser.disallow_all = True
            except Exception:
                self.parser = None

    def can_fetch(self, url):
        if self.ignore or self.parser is None:
            return True
        try:
            return self.parser.can_fetch(USER_AGENT, url)
        except Exception:
            return True


# --------------------------------------------------------------------------
# Extraction helpers
# --------------------------------------------------------------------------

def parse_custom_field(spec):
    """Parse '--field name=.selector' or '--field name=.selector::attr(href)'."""
    name, _, selector = spec.partition("=")
    attr = None
    if "::attr(" in selector:
        selector, attr_part = selector.split("::attr(")
        attr = attr_part.rstrip(")")
    return name, selector, attr


def extract_custom_fields(soup, field_specs):
    results = []
    for name, selector, attr in field_specs:
        for el in soup.select(selector):
            if attr:
                value = el.get(attr)
            else:
                value = el.get_text(strip=True)
            if value:
                results.append((name, value))
    return results


def fetch_page(url, timeout=15):
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    return resp


def same_domain(url1, url2):
    return urlparse(url1).netloc == urlparse(url2).netloc


# --------------------------------------------------------------------------
# Core scrape logic
# --------------------------------------------------------------------------

def scrape_url(conn, url, field_specs, force=False):
    if not force and already_scraped(conn, url):
        print(f"  [skip] already scraped: {url}")
        return []

    try:
        resp = fetch_page(url)
    except requests.RequestException as e:
        print(f"  [error] {url} -> {e}")
        return []

    status = resp.status_code
    discovered_links = []

    if status != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
        cur = conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO pages (url, title, meta_description, status_code, fetched_at, raw_text) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (url, None, None, status, datetime.now(timezone.utc).isoformat(), None),
        )
        conn.commit()
        print(f"  [{status}] {url} (non-HTML or error, not parsed)")
        return discovered_links

    soup = BeautifulSoup(resp.text, "lxml")

    title = soup.title.get_text(strip=True) if soup.title else None
    meta_desc_tag = soup.find("meta", attrs={"name": "description"})
    meta_desc = meta_desc_tag["content"].strip() if meta_desc_tag and meta_desc_tag.get("content") else None
    raw_text = soup.get_text(separator="\n", strip=True)

    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO pages (url, title, meta_description, status_code, fetched_at, raw_text) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (url, title, meta_desc, status, datetime.now(timezone.utc).isoformat(), raw_text),
    )

    # links
    for a in soup.find_all("a", href=True):
        target = urljoin(url, a["href"])
        link_text = a.get_text(strip=True)
        cur.execute(
            "INSERT INTO links (source_url, target_url, link_text) VALUES (?, ?, ?)",
            (url, target, link_text),
        )
        discovered_links.append(target)

    # images
    for img in soup.find_all("img", src=True):
        image_url = urljoin(url, img["src"])
        alt_text = img.get("alt", "")
        cur.execute(
            "INSERT INTO images (source_url, image_url, alt_text) VALUES (?, ?, ?)",
            (url, image_url, alt_text),
        )

    # custom fields
    if field_specs:
        for name, value in extract_custom_fields(soup, field_specs):
            cur.execute(
                "INSERT INTO custom_fields (url, field_name, field_value) VALUES (?, ?, ?)",
                (url, name, value),
            )

    conn.commit()
    print(f"  [200] {url}  (title: {title!r})")
    return discovered_links


def crawl(start_url, db_path, max_pages, max_depth, delay, field_specs,
          ignore_robots, force, stay_on_domain=True):
    conn = init_db(db_path)
    robots = RobotsChecker(start_url, ignore=ignore_robots)
    if robots.parser is not None:
        delay = max(delay, robots.parser.crawl_delay(USER_AGENT) or 0)

    queue = deque([(start_url, 0)])
    visited = set()
    scraped_count = 0

    while queue and scraped_count < max_pages:
        url, depth = queue.popleft()
        if url in visited:
            continue
        visited.add(url)

        if stay_on_domain and not same_domain(url, start_url):
            continue

        if not robots.can_fetch(url):
            print(f"  [robots] disallowed, skipping: {url}")
            continue

        links = scrape_url(conn, url, field_specs, force=force)
        scraped_count += 1

        if depth < max_depth:
            for link in links:
                # skip fragments, mailto, tel, javascript
                if link.startswith(("mailto:", "tel:", "javascript:")):
                    continue
                if "#" in link:
                    link = link.split("#")[0]
                if link and link not in visited:
                    queue.append((link, depth + 1))

        if queue and scraped_count < max_pages:
            time.sleep(delay)

    conn.close()
    print(f"\nDone. Scraped {scraped_count} page(s) into '{db_path}'.")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Scrape a website into a SQLite database.")
    parser.add_argument("url", nargs="?", help="Starting URL to scrape")
    parser.add_argument(
        "--db",
        default=str(Path(__file__).with_name("scraped_data.db")),
        help="SQLite database file (default: scraped_data.db next to this script)",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--crawl", action="store_true", help="Follow same-domain links (default)")
    mode_group.add_argument("--single-page", action="store_true", help="Scrape only the starting URL")
    parser.add_argument("--max-pages", type=int, default=20, help="Maximum pages to scrape (default: 20)")
    parser.add_argument("--max-depth", type=int, default=1, help="Maximum link-following depth (default: 1)")
    parser.add_argument("--delay", type=float, default=1.0, help="Minimum seconds between requests (default: 1.0)")
    parser.add_argument("--field", action="append", default=[],
                         help="Custom field to extract, e.g. --field price=.price-tag "
                              "or --field link=a.product::attr(href). Can repeat.")
    parser.add_argument("--ignore-robots", action="store_true", help="Ignore robots.txt (use responsibly)")
    parser.add_argument("--force", action="store_true", help="Re-scrape URLs even if already in the database")
    args = parser.parse_args()

    if not args.url:
        try:
            args.url = input("Enter the URL to scrape: ").strip()
        except EOFError:
            args.url = ""
        if not args.url:
            parser.error("a URL is required; pass it as an argument or enter it when prompted")

    field_specs = [parse_custom_field(f) for f in args.field]

    crawl_enabled = not args.single_page
    max_pages = args.max_pages if crawl_enabled else 1
    max_depth = args.max_depth if crawl_enabled else 0

    print(f"Starting scrape of {args.url}")
    print(f"  Database: {args.db}")
    print(f"  Mode: {'crawl (up to ' + str(max_pages) + ' pages, depth ' + str(max_depth) + ')' if crawl_enabled else 'single page'}")
    if field_specs:
        print(f"  Custom fields: {[f[0] for f in field_specs]}")
    print()

    crawl(
        start_url=args.url,
        db_path=args.db,
        max_pages=max_pages,
        max_depth=max_depth,
        delay=args.delay,
        field_specs=field_specs,
        ignore_robots=args.ignore_robots,
        force=args.force,
    )


if __name__ == "__main__":
    main()
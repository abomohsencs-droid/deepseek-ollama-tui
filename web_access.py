"""Read web pages and search results without an account, browser cookies or API keys."""

import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

MAX_BYTES = 2 * 1024 * 1024


def web_url(value):
    parts = urllib.parse.urlsplit(value)
    if (parts.scheme not in {"http", "https"} or not parts.hostname
            or parts.username is not None or parts.password is not None
            or any(not c.isprintable() or c.isspace() for c in value)):
        raise ValueError("Use an HTTP or HTTPS URL without embedded credentials.")
    return value


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return super().redirect_request(request, fp, code, message, headers, web_url(new_url))


def get(url):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirects())
    request = urllib.request.Request(web_url(url), headers={"User-Agent": "Mozilla/5.0 (compatible; LocalOllamaTUI/1.2)"})
    with client.open(request, timeout=12) as response:
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("This page exceeds the 2 MiB reader limit.")
        encoding = response.headers.get_content_charset() or "utf-8"
        return response.geturl(), response.headers.get_content_type(), data.decode(encoding, "replace")


class Page(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.hidden = 0
        self.words = []
        self.links = []
        self.anchor = None
        self.skip = {"script", "style", "noscript", "template", "svg"}

    def handle_starttag(self, tag, attrs):
        if tag in self.skip:
            self.hidden += 1
        if tag == "a" and not self.hidden:
            attrs = dict(attrs)
            self.anchor = (attrs.get("href") or "", attrs.get("class") or "", [])

    def handle_endtag(self, tag):
        if tag in self.skip:
            self.hidden = max(0, self.hidden - 1)
        if tag == "a" and self.anchor:
            href, classes, words = self.anchor
            self.anchor = None
            address = urllib.parse.urljoin(self.url, href)
            if href and words and address.startswith(("https://", "http://")):
                self.links.append((" ".join(words), address, classes.split()))

    def handle_data(self, text):
        words = " ".join(text.split())
        if words and not self.hidden:
            self.words.append(words)
            if self.anchor:
                self.anchor[2].append(words)


def page_text(url, markup):
    page = Page(url)
    page.feed(markup)
    links = list(dict.fromkeys(f"{name} — {href}" for name, href, _ in page.links))
    return " ".join(page.words)[:10500] + "\n\nLinks\n" + "\n".join(links[:30])[:3500]


def read_page(url):
    final, kind, content = get(url)
    if kind in {"text/html", "application/xhtml+xml"}:
        content = page_text(final, content)
    elif not (kind.startswith("text/") or kind in {"application/json", "application/xml"}):
        raise ValueError("This reader supports text, HTML, JSON and XML.")
    return final + "\n" + content[:14000]


def search(query):
    if not query.strip() or len(query) > 500:
        raise ValueError("Enter a search query of 1–500 characters.")
    params = urllib.parse.urlencode({"q": query})
    try:
        url, _, html = get("https://lite.duckduckgo.com/lite/?" + params)
        page = Page(url)
        page.feed(html)
        hits = []
        for name, link, classes in page.links:
            if "result-link" not in classes:
                continue
            parts = urllib.parse.urlsplit(link)
            if parts.hostname in {"duckduckgo.com", "lite.duckduckgo.com"} and parts.path == "/l/":
                link = urllib.parse.parse_qs(parts.query).get("uddg", [""])[0]
            hits.append(f"{name}\n{web_url(link)}")
        if hits:
            return "DuckDuckGo\n" + "\n\n".join(hits[:6])[:7000]
    except (ValueError, OSError, LookupError):
        pass
    _, _, rss = get("https://www.bing.com/search?format=rss&" + params)
    items = ET.fromstring(rss).findall("./channel/item")
    hits = [f"{item.findtext('title')}\n{web_url(item.findtext('link') or '')}" for item in items[:6]]
    if not hits:
        raise ValueError("The search providers returned no results. Try another query or use /web URL.")
    return "Bing\n" + "\n\n".join(hits)[:7000]

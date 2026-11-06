"""Test helper: reads a page's head into what the search and share tests check: the title, each meta tag by name or property (and how often it appears) and the links with their attributes."""

from html.parser import HTMLParser


class Head(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.title, self.meta, self.counts, self.links = "", {}, {}, []
        self._in_title = False
        self.feed(html.split("</head>")[0])

    def handle_starttag(self, tag, attrs):
        found = dict(attrs)
        if tag == "meta":
            key = found.get("property") or found.get("name")
            if key:
                self.meta[key] = found.get("content", "")
                self.counts[key] = self.counts.get(key, 0) + 1
        elif tag == "link":
            self.links.append(found)
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data

    def link(self, rel):
        """The address of the one link with this rel (canonical), or None."""
        found = [link["href"] for link in self.links if link.get("rel") == rel]
        assert len(found) <= 1, f"{rel} appears {len(found)} times"
        return found[0] if found else None

    def alternates(self):
        """{hreflang: address} of the language links."""
        return {
            link["hreflang"]: link["href"]
            for link in self.links
            if link.get("rel") == "alternate" and "hreflang" in link
        }

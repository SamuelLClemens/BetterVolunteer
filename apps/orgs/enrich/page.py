"""Reads one nonprofit's front page (R3): description, public phone and email, the logo and the cover picture it names. Pure parsing of text already fetched; nothing here touches the network."""

import contextlib
import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin

MAX_HTML = 500_000


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.icons, self.mail, self.tel, self.ld, self.imgs = {}, [], [], [], [], []
        self._script = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key and "content" in a:
                self.meta.setdefault(key, a["content"])
        elif tag == "link" and a.get("href"):
            rel = a.get("rel", "").lower().split()
            if "apple-touch-icon" in rel or "icon" in rel:
                self.icons.append((a["href"], a.get("sizes", ""), "apple-touch-icon" in rel))
        elif tag == "img" and a.get("src") and not a.get("src", "").startswith("data:"):
            if "logo" in " ".join(a.get(k, "") for k in ("src", "alt", "class", "id")).lower():
                self.imgs.append(a["src"])
        elif tag == "a":
            href = a.get("href", "")
            if href.lower().startswith("mailto:"):
                self.mail.append(href[7:].split("?")[0])
            elif href.lower().startswith("tel:"):
                self.tel.append(href[4:])
        elif tag == "script" and "ld+json" in a.get("type", "").lower():
            self._script = []

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.ld.append("".join(self._script))
            self._script = None


def _walk(node):
    """Every dict in a JSON-LD value, however nested."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _icon_size(sizes):
    match = re.match(r"(\d+)x(\d+)", sizes or "")
    return int(match.group(1)) if match else 0


def parse(html_text, base):
    """{description, phone, email, logo, cover} from a page's text and its address; a value that is not there is ''. `logo` and `cover` are absolute addresses, not yet fetched."""
    reader = _Reader()
    with contextlib.suppress(Exception):  # broken markup must never stop a batch
        reader.feed(html_text[:MAX_HTML])
        reader.close()
    found = {"description": "", "phone": "", "email": "", "logo": "", "cover": ""}
    found["description"] = reader.meta.get("og:description") or reader.meta.get("description", "")
    logo = ""
    for blob in reader.ld:
        try:
            data = json.loads(blob)
        except ValueError:
            continue
        for node in _walk(data):
            if not ({"logo", "telephone", "email"} & set(node)):
                continue
            image = node.get("logo")
            image = image.get("url") if isinstance(image, dict) else image
            logo = logo or (image if isinstance(image, str) else "")
            for key, slot in (("telephone", "phone"), ("email", "email")):
                if isinstance(node.get(key), str) and not found[slot]:
                    found[slot] = node[key].replace("mailto:", "")
    if not logo and reader.icons:
        ranked = sorted(reader.icons, key=lambda i: (i[2], _icon_size(i[1])), reverse=True)
        top = ranked[0]
        if top[2] or _icon_size(top[1]) >= 96:  # a 16 px favicon is not a profile picture
            logo = top[0]
    if not logo and reader.imgs:
        logo = reader.imgs[0]  # the first picture the page itself calls a logo
    found["phone"] = found["phone"] or (reader.tel[0] if reader.tel else "")
    found["email"] = found["email"] or (reader.mail[0] if reader.mail else "")
    cover = reader.meta.get("og:image") or reader.meta.get("twitter:image", "")
    found["logo"] = urljoin(base, logo) if logo else ""
    found["cover"] = urljoin(base, cover) if cover else ""
    if found["cover"] == found["logo"]:
        found["cover"] = ""
    return found

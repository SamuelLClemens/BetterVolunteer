"""Template tag {% capture as name %}...{% endcapture %}: keeps what its body renders in a variable as one line of plain text, escaped once, so a page's title and description, written once in blocks, can feed the link-preview tags and sit inside a tag's attribute (a translation may hold a double quote)."""

from html.parser import HTMLParser

from django import template
from django.utils.html import escape

register = template.Library()


class _Text(HTMLParser):
    """The text of an HTML fragment: tags are dropped and entities read (`&amp;` is `&`), so "Q&A" stays as typed."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain(fragment):
    reader = _Text()
    reader.feed(fragment)
    reader.close()
    return "".join(reader.parts)


class CaptureNode(template.Node):
    def __init__(self, nodelist, name):
        self.nodelist = nodelist
        self.name = name

    def render(self, context):
        # A variable's text arrives escaped and a translation arrives as written (it may hold a quote that would end an attribute),
        # so the body is read back to plain text, its spaces and line breaks become one space, and it is escaped once.
        text = " ".join(plain(self.nodelist.render(context)).split())
        context[self.name] = escape(
            text
        )  # escape() returns text marked safe, so it prints as it is
        return ""


@register.tag
def capture(parser, token):
    bits = token.split_contents()
    if len(bits) != 3 or bits[1] != "as":
        raise template.TemplateSyntaxError("capture takes 'as <name>'")
    nodelist = parser.parse(("endcapture",))
    parser.delete_first_token()
    return CaptureNode(nodelist, bits[2])

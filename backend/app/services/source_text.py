"""Decode supported media and extract text; offsets refer to this rendered text."""

from email.message import Message
from html.parser import HTMLParser

_BLOCK = frozenset('article main section div p br h1 h2 h3 h4 h5 h6 hr li tr'.split())
_SKIP = frozenset('head title script style nav footer header aside form template noscript svg iframe object blockquote'.split())
_VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())
_CHARSETS = frozenset({'utf-8', 'utf8', 'ascii', 'us-ascii', 'iso-8859-1', 'windows-1252', 'windows-1256'})


class _ReadableHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[tuple[str, bool]] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        suppressed = tag in _SKIP or 'hidden' in attributes or attributes.get('aria-hidden') == 'true'
        if not self.hidden:
            if tag in _BLOCK or (suppressed and tag in _SKIP):
                self.parts.append('\n')
            if tag == 'q' and not suppressed:
                self.parts.append('«')
        if tag not in _VOID:
            if len(self.stack) >= 128:
                raise ValueError('HTML nesting exceeds limit')
            self.stack.append((tag, suppressed))
            self.hidden += suppressed

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID and not self.stack[-1][1]:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                was_hidden = self.hidden
                self.hidden -= sum(hidden for _, hidden in self.stack[index:])
                del self.stack[index:]
                if tag in {'q', 'blockquote'} and not was_hidden:
                    self.parts.append('»')
                if tag in _BLOCK and not self.hidden:
                    self.parts.append('\n')
                break

    def handle_data(self, data):
        if not self.hidden:
            # HTML source indentation is not a paragraph boundary.
            self.parts.append(data.replace('\r', ' ').replace('\n', ' ').replace('\t', ' '))


def extract_text(content_type: str, body: bytes) -> tuple[str, str]:
    """Return media type and extracted text, or raise ValueError on invalid content."""
    message = Message()
    message['Content-Type'] = content_type
    media_type = message.get_content_type()
    charset = message.get_content_charset() or 'utf-8'
    if media_type not in {'text/plain', 'text/html'} or charset not in _CHARSETS:
        raise ValueError('Unsupported text format')
    text = body.decode('utf-8-sig' if charset in {'utf-8', 'utf8'} else charset)
    if any(ord(char) < 32 and char not in '\t\r\n' for char in text):
        raise ValueError('Non-text control characters')
    if media_type == 'text/plain':
        return media_type, text if text.strip() else ''
    parser = _ReadableHTML()
    parser.feed(text)
    parser.close()
    lines = (' '.join(line.split()) for line in ''.join(parser.parts).split('\n'))
    return media_type, '\n'.join(line for line in lines if line)

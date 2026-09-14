import re
from dataclasses import dataclass


# Batas resmi Telegram Bot API.
#
# sendMessage.text : 1..4096 karakter
# media caption    : 0..1024 karakter
TELEGRAM_MESSAGE_CHAR_LIMIT = 4096
TELEGRAM_CAPTION_CHAR_LIMIT = 1024

# Jumlah maksimum panggilan Telegram per recipient untuk
# satu broadcast snapshot. Ini bukan batas Telegram,
# melainkan guard supaya konfigurasi template yang salah
# ditolak sebelum Telegram dipanggil, alih-alih mengirim
# puluhan pesan ke ribuan recipient.
MAX_TELEGRAM_PARTS_PER_BROADCAST = 10


class TelegramHtmlValidationError(ValueError):
    """Caption/teks broadcast bukan Telegram HTML yang aman.

    Dipakai sebagai fail-closed guard: dipanggil SEBELUM
    panggilan Telegram pertama sehingga snapshot yang tidak
    dapat dipecah dengan aman ditolak, bukan dikirim
    sebagian lalu gagal di tengah.
    """


# Tag yang benar-benar didukung Telegram ``parse_mode=HTML``
# dan dipakai oleh formatter kanonik project ini. Sengaja
# dibatasi; bukan dukungan browser HTML yang luas.
_SUPPORTED_TAGS = frozenset(
    {
        "b",
        "strong",
        "i",
        "em",
        "u",
        "ins",
        "s",
        "strike",
        "del",
        "tg-spoiler",
        "span",
        "blockquote",
        "code",
        "pre",
        "a",
    }
)

# Tag yang boleh membawa atribut, beserta aturannya.
_SPOILER_CLASS = "tg-spoiler"

_TAG_START_RE = re.compile(
    r"<(?:[A-Za-z]|/)"
)

_TAG_NAME_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9-]*)"
)

_ATTR_RE = re.compile(
    r"([A-Za-z_:][-A-Za-z0-9_:.]*)"
    r"(?:\s*=\s*"
    r"(\"[^\"]*\"|'[^']*'|[^\s\"'>]+)"
    r")?"
)

# Entity Telegram yang harus tetap atomik saat dipotong:
# named entity kanonik dan numeric entity (desimal/hex).
_ENTITY_RE = re.compile(
    r"&(?:"
    r"#[0-9]+"
    r"|#[xX][0-9A-Fa-f]+"
    r"|[A-Za-z][A-Za-z0-9]*"
    r");"
)

# Named entity yang benar-benar diterima Telegram
# ``parse_mode=HTML``. Named entity lain ditolak fail-closed
# supaya tidak dikirim lalu ditolak Telegram di tengah barisan.
_SUPPORTED_NAMED_ENTITIES = frozenset(
    {
        "amp",
        "lt",
        "gt",
        "quot",
    }
)

_NAMED_ENTITY_RE = re.compile(
    r"&([A-Za-z][A-Za-z0-9]*);"
)


@dataclass(frozen=True)
class TelegramHtmlTextChunk:
    """Satu unit aman untuk ``sendMessage``.

    ``text`` selalu 1..TELEGRAM_MESSAGE_CHAR_LIMIT dan
    tidak pernah memotong tag HTML/entity di tengah.
    """

    text: str
    index: int
    total: int


@dataclass(frozen=True)
class _HtmlToken:
    raw: str
    kind: str
    name: str | None = None
    is_close: bool = False
    open_raw: str | None = None


def _find_tag_end(
    text: str,
    start: int,
) -> int:
    """Cari ``>`` penutup tag, menghormati nilai atribut.

    ``>`` di dalam nilai yang di-quote bukan penutup tag.
    """
    index = start + 1
    quote: str | None = None

    while index < len(text):
        char = text[index]

        if quote is not None:
            if char == quote:
                quote = None

        elif char in "\"'":
            quote = char

        elif char == ">":
            return index

        index += 1

    return -1


def _parse_attributes(
    raw: str,
) -> dict[str, str | None]:
    attributes: dict[
        str,
        str | None,
    ] = {}

    position = 0

    for match in _ATTR_RE.finditer(raw):
        if raw[position : match.start()].strip():
            raise TelegramHtmlValidationError(
                "Atribut HTML tidak valid."
            )

        name = match.group(1).lower()

        value = match.group(2)

        if name in attributes:
            raise TelegramHtmlValidationError(
                f"Atribut HTML duplikat: {name}."
            )

        if value is None:
            attributes[name] = None

        elif value[0] in "\"'" and value.endswith(
            value[0]
        ):
            attributes[name] = value[1:-1]

        else:
            attributes[name] = value

        position = match.end()

    if raw[position:].strip():
        raise TelegramHtmlValidationError(
            "Atribut HTML tidak valid."
        )

    return attributes


def _validate_attributes(
    name: str,
    attributes: dict[
        str,
        str | None,
    ],
) -> None:
    if name == "a":
        if set(attributes) != {"href"}:
            raise TelegramHtmlValidationError(
                "Tag <a> harus membawa atribut "
                "href saja."
            )

        href = attributes.get("href")

        if not href:
            raise TelegramHtmlValidationError(
                "Tag <a> membutuhkan href yang "
                "tidak kosong."
            )

        return

    if name == "span":
        if set(attributes) != {"class"}:
            raise TelegramHtmlValidationError(
                "Tag <span> hanya mendukung "
                "class=\"tg-spoiler\"."
            )

        if (
            attributes.get("class")
            != _SPOILER_CLASS
        ):
            raise TelegramHtmlValidationError(
                "Tag <span> hanya mendukung "
                "class=\"tg-spoiler\"."
            )

        return

    if name == "code":
        if not set(attributes).issubset(
            {"class"}
        ):
            raise TelegramHtmlValidationError(
                "Tag <code> hanya mendukung "
                "atribut class."
            )

        return

    if name == "blockquote":
        if not set(attributes).issubset(
            {"expandable"}
        ):
            raise TelegramHtmlValidationError(
                "Tag <blockquote> hanya mendukung "
                "atribut expandable."
            )

        if (
            "expandable" in attributes
            and attributes["expandable"] is not None
        ):
            raise TelegramHtmlValidationError(
                "Atribut expandable tidak "
                "membawa nilai."
            )

        return

    if attributes:
        raise TelegramHtmlValidationError(
            f"Tag <{name}> tidak menerima "
            "atribut."
        )


def _tokenize(
    text: str,
) -> list[_HtmlToken]:
    """Ubah ``text`` menjadi token atomik + validasi fail-closed.

    Token adalah tag HTML utuh, entity utuh, atau satu
    karakter teks. Validasi mencakup tag yang didukung,
    atribut yang sah, dan nesting yang seimbang. HTML yang
    tidak aman ditolak di sini, sebelum Telegram dipanggil.
    """
    tokens: list[_HtmlToken] = []

    stack: list[str] = []

    index = 0

    length = len(text)

    while index < length:
        char = text[index]

        if char == "<" and _TAG_START_RE.match(
            text,
            index,
        ):
            end = _find_tag_end(
                text,
                index,
            )

            if end == -1:
                raise TelegramHtmlValidationError(
                    "Tag HTML tidak ditutup dengan "
                    "'>'."
                )

            raw = text[index : end + 1]

            inner = raw[1:-1]

            is_close = inner.startswith("/")

            if is_close:
                inner = inner[1:]

            stripped = inner.strip()

            if stripped.endswith("/"):
                raise TelegramHtmlValidationError(
                    "Self-closing tag tidak "
                    "didukung Telegram HTML."
                )

            name_match = _TAG_NAME_RE.match(
                stripped
            )

            if not name_match:
                raise TelegramHtmlValidationError(
                    "Nama tag HTML tidak valid."
                )

            name = name_match.group(1).lower()

            if name not in _SUPPORTED_TAGS:
                raise TelegramHtmlValidationError(
                    f"Tag <{name}> tidak didukung "
                    "Telegram HTML project ini."
                )

            attributes = _parse_attributes(
                stripped[name_match.end() :]
            )

            if is_close:
                if attributes:
                    raise TelegramHtmlValidationError(
                        "Tag penutup tidak menerima "
                        "atribut."
                    )

                if not stack or stack[-1] != name:
                    raise TelegramHtmlValidationError(
                        "Nesting tag HTML tidak "
                        "seimbang."
                    )

                stack.pop()

            else:
                _validate_attributes(
                    name,
                    attributes,
                )

                stack.append(name)

            tokens.append(
                _HtmlToken(
                    raw=raw,
                    kind="tag",
                    name=name,
                    is_close=is_close,
                    open_raw=(
                        None if is_close else raw
                    ),
                )
            )

            index = end + 1

            continue

        if char == "<":
            raise TelegramHtmlValidationError(
                "Karakter '<' tidak membentuk tag "
                "HTML yang valid; gunakan &lt;."
            )

        if char == "&":
            entity_match = _ENTITY_RE.match(
                text,
                index,
            )

            if not entity_match:
                raise TelegramHtmlValidationError(
                    "Karakter '&' tidak membentuk "
                    "HTML entity yang valid; gunakan "
                    "&amp;."
                )

            raw_entity = entity_match.group(0)

            named_match = (
                _NAMED_ENTITY_RE.fullmatch(
                    raw_entity
                )
            )

            if named_match and (
                named_match.group(1).lower()
                not in _SUPPORTED_NAMED_ENTITIES
            ):
                raise TelegramHtmlValidationError(
                    "Named HTML entity "
                    f"{raw_entity} tidak didukung "
                    "Telegram HTML."
                )

            tokens.append(
                _HtmlToken(
                    raw=raw_entity,
                    kind="text",
                )
            )

            index = entity_match.end()

            continue

        tokens.append(
            _HtmlToken(
                raw=char,
                kind="text",
            )
        )

        index += 1

    if stack:
        raise TelegramHtmlValidationError(
            "Tag HTML tidak ditutup: "
            + ", ".join(stack)
            + "."
        )

    return tokens


def validate_telegram_html(text: str) -> None:
    """Fail-closed validation untuk ``parse_mode=HTML``.

    Mengangkat ``TelegramHtmlValidationError`` jika ``text``
    memuat tag/atribut yang tidak didukung atau nesting yang
    tidak seimbang. Tidak mengubah content; hanya menolak.
    """
    _tokenize(text)


def _closing_markup(
    open_tags: list[tuple[str, str]],
) -> str:
    return "".join(
        f"</{name}>"
        for name, _ in reversed(open_tags)
    )


def _plan_parts(
    text: str,
    *,
    limit: int,
) -> list[str]:
    tokens = _tokenize(text)

    if not tokens:
        return [""]

    parts: list[str] = []

    open_tags: list[tuple[str, str]] = []

    index = 0
    total = len(tokens)

    while index < total:
        prefix = "".join(
            opening
            for _, opening in open_tags
        )

        local_stack = list(open_tags)

        body: list[str] = []
        body_length = 0

        cursor = index

        while cursor < total:
            token = tokens[cursor]

            if token.kind == "tag":
                if token.is_close:
                    next_stack = local_stack[:-1]

                else:
                    next_stack = local_stack + [
                        (
                            token.name or "",
                            token.open_raw or "",
                        )
                    ]

            else:
                next_stack = local_stack

            prospective = (
                len(prefix)
                + body_length
                + len(token.raw)
                + len(
                    _closing_markup(
                        next_stack
                    )
                )
            )

            if prospective > limit:
                if not body:
                    raise TelegramHtmlValidationError(
                        "Potongan Telegram tidak "
                        "dapat dibentuk tanpa "
                        "melewati batas ukuran yang "
                        "dikonfigurasi."
                    )

                break

            body.append(token.raw)
            body_length += len(token.raw)
            local_stack = next_stack
            cursor += 1

        if cursor == index:
            raise TelegramHtmlValidationError(
                "Potongan Telegram kosong."
            )

        parts.append(
            prefix
            + "".join(body)
            + _closing_markup(local_stack)
        )

        open_tags = local_stack
        index = cursor

    return parts


def split_telegram_html_text(
    text: str,
    *,
    limit: int = TELEGRAM_MESSAGE_CHAR_LIMIT,
) -> list[str]:
    """Pecah ``text`` menjadi bagian <= ``limit``.

    Jaminan:

    - ``limit`` harus > 0;
    - TIDAK ADA truncation: content logis lengkap
      (tanpa markup yang disuntikkan) tetap utuh;
    - potongan tidak pernah jatuh di dalam tag HTML
      maupun entity (``&amp;`` tetap atomik);
    - tag yang masih terbuka pada batas potong
      ditutup di akhir bagian dan dibuka kembali di
      awal bagian berikutnya memakai opening tag
      LENGKAP beserta atributnya (mis. ``href`` pada
      ``<a>``);
    - nesting dibuka ulang dengan urutan yang benar;
    - setiap bagian, setelah closing/reopening
      markup, tetap <= ``limit``;
    - HTML malformed/tidak didukung ditolak dengan
      ``TelegramHtmlValidationError`` sebelum ada
      bagian yang dikirim.
    """
    if limit <= 0:
        raise ValueError(
            "limit harus > 0"
        )

    if not text:
        return [""]

    return _plan_parts(
        text,
        limit=limit,
    )


def build_telegram_chunks(
    text: str,
    *,
    limit: int = TELEGRAM_MESSAGE_CHAR_LIMIT,
) -> list[TelegramHtmlTextChunk]:
    parts = split_telegram_html_text(
        text,
        limit=limit,
    )

    total = len(parts)

    return [
        TelegramHtmlTextChunk(
            text=part,
            index=index,
            total=total,
        )
        for index, part in enumerate(
            parts
        )
    ]


def caption_fits_telegram_limit(
    caption: str | None,
    *,
    limit: int = TELEGRAM_CAPTION_CHAR_LIMIT,
) -> bool:
    if caption is None:
        return True

    return len(caption) <= limit

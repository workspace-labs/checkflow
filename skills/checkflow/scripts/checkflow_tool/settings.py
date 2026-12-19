"""Select optional settings files and extract simple string pairs without executing them."""

import json
import re


MAX_BYTES = 1024 * 1024
EXTENSIONS = (".toml", ".ini", ".cfg", ".json", ".yaml", ".yml")
EXAMPLE_PARTS = {"example", "sample", "template", "dist"}
KEY = re.compile(r"""^(?:export\s+)?(['"]?)([A-Za-z_][A-Za-z0-9_.-]*)\1\s*[:=](.*)$""")
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
NUMBER = re.compile(
    r"[+-]?(?:(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?|0x[0-9a-f]+|0o[0-7]+|0b[01]+|\.?(?:inf|nan))",
    re.IGNORECASE,
)


def selected(relative):
    name = relative.rsplit("/", 1)[-1]
    lower = name.casefold()
    if not (name == ".env" or name.startswith(".env.") or lower.endswith(EXTENSIONS)):
        return False
    return EXAMPLE_PARTS.isdisjoint(re.split(r"[\W_]+", lower))


def labels(name):
    simple = name.replace("-", "_").replace(".", "_")
    # Mixed case can also occur inside a single word, as in PaSsWoRd.
    return simple.upper(), CAMEL.sub("_", simple).upper()


def json_pairs(text):
    # Visit every object, including those inside arrays. Only return pairs once
    # the whole file parses, including when a key occurs more than once.
    pairs = []

    def collect(items):
        for name, value in items:
            if isinstance(value, str) and value and "\n" not in value and "\r" not in value:
                pairs.append((name, value))

    def invalid_constant(_):
        raise ValueError

    try:
        json.loads(text, object_pairs_hook=collect, parse_constant=invalid_constant,
                   parse_int=lambda _: None, parse_float=lambda _: None)
    except (ValueError, RecursionError):
        return ()
    return pairs


def scalar(raw):
    if not raw or raw.startswith(("#", ";", "[", "{")):
        return None
    if raw[0] in "\"'":
        value, end, tail = raw[1:].partition(raw[0])
        if end and (not tail.strip() or tail.lstrip().startswith(("#", ";"))):
            return value
        return None
    if raw.lower() in ("true", "false", "null", "~") or NUMBER.fullmatch(raw.replace("_", "")):
        return None
    return raw


def match_pair(line):
    if not line.startswith(("- ", "-\t")):
        return KEY.fullmatch(line)
    item = line[1:].lstrip()
    # A quoted key still belongs to the pair. Only unwrap a whole quoted item.
    match = KEY.fullmatch(item)
    if match or not item.startswith(("'", '"')):
        return match
    pair = scalar(item)
    return KEY.fullmatch(pair.strip()) if pair else None


def line_pairs(text):
    lines = text.splitlines()
    triple = None
    block_indent = None
    continued = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if continued:
            continued = stripped.endswith("\\")
            continue
        if triple:
            if triple in line:
                triple = None
            continue
        if not stripped or stripped.startswith(("#", ";")):
            continue
        indent = len(line) - len(line.lstrip())
        if block_indent is not None:
            if indent > block_indent:
                continue
            block_indent = None
        match = match_pair(stripped)
        if not match:
            continue
        raw = match[3].strip()
        if raw.startswith(('"""', "'''")):
            if raw[:3] not in raw[3:]:
                triple = raw[:3]
            continue
        if raw.startswith(("|", ">")) or (raw.startswith(("'", '"')) and raw[0] not in raw[1:]):
            block_indent = indent
            continue
        if not raw.startswith(("'", '"')):
            raw = re.split(r"\s[#;]", raw, maxsplit=1)[0].rstrip()
            if raw.endswith("\\") and not raw.startswith(("#", ";")):
                continued = True
                continue
        # A continuation is part of the value, never a separate literal.
        if raw and not raw.startswith(("#", ";")) and index + 1 < len(lines):
            following = lines[index + 1]
            tail = following.lstrip()
            if (len(following) - len(tail) > indent and tail
                    and not tail.startswith(("#", ";", "[")) and not KEY.fullmatch(tail)):
                block_indent = indent
                continue
        value = scalar(raw)
        if value:
            yield match[2], value


def pairs(name, raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError:
        return ()
    return json_pairs(text) if name.lower().endswith(".json") else line_pairs(text)

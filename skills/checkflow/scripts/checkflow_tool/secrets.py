"""Find known literal settings values without displaying them."""

import re
from dataclasses import dataclass
from functools import cached_property

from . import settings

SETTING_FILES = (".env", ".env.local")
ASSIGNMENT = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")
SECRET_NAME = re.compile(
    r"(?:^|_)(?:PASSWORD|PASSWD|PASSCODE|SECRET|TOKEN|CREDENTIALS?|API_KEY|PRIVATE_KEY|ACCESS_KEY)(?:_|$)"
)
LITERAL = re.compile(r"""^(?:"([^"]*)"|'([^']*)'|([^"'\s][^#]*?))\s*(?:\s+#.*)?$""")
QUOTED_END = r"(?=$|[\s,.;:!?)\]}\x60])"
ASSIGNMENT_END = r"(?=$|[\s)\]}\x60]|[,.;:!?](?=$|[\s)\]}\x60]))"
FIELD_END = r"(?=[ \t]*(?:$|[)\]}\x60]|[,.;!?](?=$|[\s)\]}\x60])))"


@dataclass(frozen=True)
class KnownSecret:
    name: str
    value: str
    distinctive: bool

    @cached_property
    def assignment(self):
        return assignment_pattern(self.name, self.value)

    def occurs_in(self, text):
        # A large setting need not become a regex unless its literal is present.
        return self.value in text and (self.distinctive or bool(self.assignment.search(text)))


def distinctive(value):
    if len(value) < 8 or any(char.isspace() for char in value):
        return False
    mixed = any(char.isalpha() for char in value) and any(char.isdigit() for char in value)
    symbol = any(not char.isalnum() and char not in "._-" for char in value)
    return mixed or symbol


def assignment_pattern(name, value):
    name = f"(?i:{re.escape(name)})"
    label = rf"""(?<!\w)(?:{name}|"{name}"|'{name}'|\x60{name}\x60|\*\*{name}\*\*)[ \t]*"""
    value = re.escape(value)
    quoted = rf"""(?:"{value}"|'{value}'|\x60{value}\x60){QUOTED_END}"""
    assignment = rf"=[ \t]*(?:{quoted}|{value}{ASSIGNMENT_END})"
    field = rf":[ \t]*(?:{quoted}|{value}{FIELD_END})"
    return re.compile(rf"{label}(?:{assignment}|{field})")


def known_values(project, *, reference, snapshot=None):
    found = set()
    for filename in SETTING_FILES:
        for line in (project.read_text(filename, snapshot=snapshot) or "").splitlines():
            setting = ASSIGNMENT.match(line)
            if not setting or not SECRET_NAME.search(setting[1].upper()):
                continue
            literal = LITERAL.fullmatch(setting[2])
            if literal:
                quoted_double, quoted_single, bare = literal.groups()
                value = bare.strip() if bare is not None else (
                    quoted_double if quoted_double is not None else quoted_single
                )
                if value:
                    found.add((setting[1].upper(), value))

    def additional(name):
        return name not in SETTING_FILES and settings.selected(name)

    for filename, raw in project.settings_files(additional, settings.MAX_BYTES):
        if snapshot is not None:
            snapshot[filename] = raw
        for name, value in settings.pairs(filename, raw):
            # Only a complete reference is safe to skip. A default can contain a literal.
            if reference.fullmatch(value):
                continue
            for label in settings.labels(name):
                if SECRET_NAME.search(label):
                    # Text patterns and both exact JSON comparisons share these labels.
                    found.add((name.upper(), value))
                    found.add((label, value))
    return [KnownSecret(name, value, distinctive(value)) for name, value in sorted(found)]


def settings_unchanged(project, inputs, expected):
    # The two strict files in SOURCE_INPUTS are already compared under the lock.
    # Check that those bytes are also the ones used to learn the secrets.
    if any(inputs[name] != expected[name] for name in SETTING_FILES):
        return False
    extra = {name: raw for name, raw in inputs.items() if name not in SETTING_FILES}
    if not extra:
        return True
    for name, raw in project.settings_files(extra.__contains__, settings.MAX_BYTES):
        if extra.pop(name) != raw:
            return False
    return not extra


def contains_secret(text, values):
    return any(secret.occurs_in(text) for secret in values)


def contains_secret_in_data(data, values):
    if not values:
        return False
    if isinstance(data, str):
        return contains_secret(data, values)
    if isinstance(data, (list, tuple)):
        return any(contains_secret_in_data(item, values) for item in data)
    if isinstance(data, dict):
        return any(
            any(name.upper() == secret.name and item == secret.value for secret in values)
            or contains_secret(name, values)
            or contains_secret_in_data(item, values)
            for name, item in data.items()
        )
    return False

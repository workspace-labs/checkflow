"""Project paths and publication of check files."""

import json
import os
import stat
import tempfile
from contextlib import contextmanager, suppress
from pathlib import Path


CURRENT = "docs/checkflow/check.json"
OUTPUT = "docs/checkflow"
OLD_SETTINGS_CHECK = "Settings come from the environment, and the example settings file holds names only"
SETTINGS_CHECK = "Settings come from the sources the project documents, and no example holds a real secret"


class Refusal(Exception):
    """A short instruction for correcting a check."""


class MixedSettingsNames(Refusal):
    """Even a partial preview cannot use two names for the settings check."""


@contextmanager
def output_access(name):
    try:
        yield
    except PermissionError:
        raise Refusal(
            f"Cannot access {name}. Close it if it is open, check its permissions, and try again."
        ) from None


def reparse_point(info):
    # Also catches Windows junctions on Python versions without Path.is_junction.
    return bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


@contextmanager
def settings_folder(path, parent=None):
    target = path if parent is None else path.name
    info = os.lstat(target, dir_fd=parent)
    if reparse_point(info) or not stat.S_ISDIR(info.st_mode):
        raise NotADirectoryError
    if os.name == "nt":
        yield None  # Windows has no directory-relative os.open.
        return
    # Pin the directory while enumerating and opening its children.
    directory = os.open(target, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield directory
    finally:
        os.close(directory)


def read_regular(folder, directory, name, limit):
    target = folder / name if directory is None else name
    before = os.lstat(target, dir_fd=directory)
    if reparse_point(before) or not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        return None
    flags = os.O_RDONLY | (os.O_BINARY if os.name == "nt" else os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(os.open(target, flags, dir_fd=directory), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(before, opened) or opened.st_size > limit:
            return None
        if directory is None and (reparse_point(folder.lstat()) or reparse_point(target.lstat())):
            return None
        raw = stream.read(limit + 1)
        return raw if len(raw) <= limit else None


def selected_files(folder, directory, prefix, include, limit):
    for name in os.listdir(folder if directory is None else directory):
        relative = prefix + name
        if include(relative):
            with suppress(OSError):
                raw = read_regular(folder, directory, name, limit)
                if raw is not None:
                    yield relative, raw


class Project:
    def __init__(self, folder):
        self.root = Path(folder).resolve()
        if not self.root.is_dir():
            raise Refusal("Choose an existing project folder.")

    def path(self, name):
        requested = Path(name)
        path = self.root / requested
        # On Windows, joining can supply the missing root or drive.
        partially_qualified = bool(requested.anchor) and not requested.is_absolute()
        if partially_qualified or (path != self.root and self.root not in path.parents):
            raise Refusal(f"Use a regular path inside the project for {name}.")
        for part in (*path.parents, path):
            if part == self.root or self.root not in part.parents:
                continue
            if part.is_symlink() or part.resolve() != part:
                raise Refusal(f"Use a regular path inside the project for {name}.")
        return path

    def read(self, name):
        path = self.path(name)
        if path.is_file():
            return path.read_bytes()
        if path.exists():
            raise Refusal(f"Use a regular file for {name}.")
        return None

    def read_output(self, name):
        with output_access(name):
            return self.read(name)

    def read_text(self, name, *, snapshot=None):
        raw = self.read(name)
        if snapshot is not None:
            snapshot[name] = raw
        if raw is None:
            return None
        try:
            return raw.decode("utf-8-sig")
        except UnicodeError:
            raise Refusal(f"Save {name} as UTF-8.") from None

    def settings_files(self, include, limit):
        """Read selected direct children only. Optional inputs can be inaccessible."""
        with suppress(OSError), settings_folder(self.root) as root:
            yield from selected_files(self.root, root, "", include, limit)
            folder = self.root / "config"
            with settings_folder(folder, root) as config:
                yield from selected_files(folder, config, "config/", include, limit)

    @contextmanager
    def writer(self):
        output = self.path(OUTPUT)
        created = not output.exists()
        output.mkdir(exist_ok=True)
        lock = self.path(f"{OUTPUT}/.write-lock")
        try:
            with lock.open("x"):
                pass
        except FileExistsError:
            raise Refusal(
                "Let the other check finish, then try again. If no check is running, "
                "remove the leftover docs/checkflow/.write-lock and retry."
            ) from None
        try:
            yield
        finally:
            lock.unlink()
            if created and not any(output.iterdir()):
                output.rmdir()

    def write(self, name, data):
        path = self.path(name)
        if not path.parent.is_dir() or (path.exists() and not path.is_file()):
            raise Refusal(f"Use a regular file for {name}.")
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            temp_path = Path(tmp.name)
            try:
                tmp.write(data)
                tmp.close()
                with output_access(name):
                    os.replace(temp_path, path)
            finally:
                temp_path.unlink(missing_ok=True)


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Refusal("Remove repeated field names from check.json.")
        result[key] = value
    return result


def normalize_settings_check(data):
    """Update only the Secrets check and its links, even in an unfinished check."""
    if not isinstance(data, dict):
        return
    old_rows = []
    has_new = False
    for section in ("checks", "problems"):
        rows = data.get(section)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict) or row.get("group") != "Secrets":
                continue
            if row.get("check") == OLD_SETTINGS_CHECK:
                old_rows.append(row)
            elif row.get("check") == SETTINGS_CHECK:
                has_new = True
    if old_rows and has_new:
        raise MixedSettingsNames("Use only one name for the settings check in Secrets and its problem links.")
    for row in old_rows:
        row["check"] = SETTINGS_CHECK


def load_check(project, name=CURRENT):
    raw = project.read(name)
    if raw is None:
        if name == CURRENT:
            raise Refusal("Run start to create docs/checkflow/check.json.")
        raise Refusal(f"Supply the finished check at {name}.")
    try:
        data = json.loads(raw, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise Refusal(f"Fix the JSON in {name}.") from None
    normalize_settings_check(data)
    return raw, data

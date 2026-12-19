"""Exercise the settings scan's file boundaries and document publication through the CLI."""

import importlib.util
import os
import shutil
import unittest

from checkflow_case import CheckflowCase, FIXTURES, snapshot
from test_project_document import DocumentCase


LIMIT = 1024 * 1024
MARKER = "fixture_settings_593x"
ASSIGNMENT = f'password = "{MARKER}"\n'.encode()

# Observe both absolute opens and names passed relative to an open directory.
WATCH_LINKS = """
import os
import runpy
import sys

def watch(event, args):
    if event not in ("open", "os.listdir", "os.scandir") or not isinstance(args[0], (str, bytes)):
        return
    name = os.path.basename(os.fsdecode(args[0]))
    if name in ("outside-settings", "outside.toml"):
        raise AssertionError("Accessed a target outside the project")
    if name in ("settings.toml", "config"):
        if event != "open" or not args[2] & getattr(os, "O_NOFOLLOW", 0):
            raise AssertionError("Followed a link")

sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
sys.addaudithook(watch)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class SettingsFileTests(CheckflowCase):
    def prepare(self):
        data = self.finished_answer()
        data["points"][0]["proof"] += f" Checked {MARKER}."
        self.write_current(data)

    def assert_skipped(self, **kwargs):
        for command in ("check", "report", "next-round"):
            run = self.success(command, **kwargs)
            self.assertEqual(run.stderr, "")
            self.assertNotIn(MARKER, run.stdout)

    def assert_refused(self, reason):
        message = self.refusal("check", reason)
        self.assertRegex(message, r"^1\. [^\r\n]+\n\Z")
        self.assertNotIn(MARKER, message)

    def test_linked_settings_file_and_linked_config_are_never_followed(self):
        self.prepare()
        outside = self.scratch / "outside-settings"
        outside.mkdir()
        target = outside / "outside.toml"
        target.write_bytes(ASSIGNMENT)
        for name, source in (("settings.toml", target), ("config", outside)):
            with self.subTest(link=name):
                link = self.project / name
                try:
                    link.symlink_to(source, target_is_directory=source.is_dir())
                except (NotImplementedError, OSError) as exc:
                    self.skipTest(f"Cannot create this test link: {exc}")
                self.assert_skipped(interpreter_args=("-B", "-c"), wrapper=(WATCH_LINKS,))
                self.assertEqual(target.read_bytes(), ASSIGNMENT)
                link.unlink()

    def test_too_large_invalid_encoding_broken_json_and_non_files_are_skipped(self):
        self.prepare()
        (self.project / "large.toml").write_bytes(ASSIGNMENT.ljust(LIMIT + 1))
        (self.project / "broken.ini").write_bytes(ASSIGNMENT + b"#\xff")
        (self.project / "broken.json").write_text(f'{{"token":"{MARKER}"}} trailing', encoding="utf-8")
        (self.project / "folder.cfg").mkdir()
        if hasattr(os, "mkfifo"):
            os.mkfifo(self.project / "pipe.yaml")
        self.assert_skipped()

    def test_a_file_at_the_limit_is_read_and_dist_is_only_a_whole_part(self):
        self.prepare()
        (self.project / "distribution.CfG").write_bytes(ASSIGNMENT.ljust(LIMIT))
        self.assert_refused("known secret")

    def test_deeper_folders_other_formats_and_example_parts_are_skipped(self):
        self.prepare()
        for name in ("deeper/config/settings.toml", "config/nested/settings.toml", "other/settings.ini",
                     "app.properties", "app.conf", "app.xml", "app.py", ".env.example", ".env.template",
                     ".env.dist", "settings-EXAMPLE.yml", "config/app_Sample.ini", "config/.env.DIST"):
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(ASSIGNMENT)
        self.assert_skipped()

    def test_root_env_files_keep_their_strict_refusals(self):
        self.prepare()
        for name in (".env", ".env.local"):
            with self.subTest(file=name):
                path = self.project / name
                path.mkdir()
                self.assert_refused(f"Use a regular file for {name}.")
                path.rmdir()
                path.write_bytes(ASSIGNMENT + b"\xff")
                self.assert_refused(f"Save {name} as UTF-8.")
                path.unlink()


# Add a blank line without changing the parsed values. Change it either just
# after scanning or as the publication lock is taken, before any output write.
CHANGE_SETTINGS = """
import os
import runpy
import sys

trigger, path = sys.argv[1:3]
sys.argv = sys.argv[3:]
if sys.argv[1] in ("translate", "confirm-translation"):
    sys.argv.extend(("--language", "ar"))
sys.path.insert(0, os.path.dirname(sys.argv[0]))
changed = []

def change(event, args):
    if event == "open" and not changed and isinstance(args[0], str):
        if args[0].replace(os.sep, "/").endswith("docs/checkflow/" + trigger):
            changed.append(path)
            with open(path, "ab") as handle:
                handle.write(b"\\n")

sys.addaudithook(change)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class SettingsPublicationTests(DocumentCase):
    def assert_change_stops_publication(self, command, name, trigger=".write-lock"):
        path = self.project / name
        expected = snapshot(self.project)
        expected[name] += b"\n"
        run = CheckflowCase.run_tool(self, command, interpreter_args=("-B", "-c"),
                                     wrapper=(CHANGE_SETTINGS, trigger, str(path)))
        message = run.stdout + run.stderr
        self.assertEqual(path.read_bytes(), expected[name], "The change did not land during the command.")
        self.assertEqual(run.returncode, 1, message)
        self.assertEqual(message, "1. Read the latest check, documents and first page, then try again.\n")
        self.assertNotIn(MARKER, message)
        self.assertEqual(snapshot(self.project), expected)

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "ReportLab is required to draw documents.")
    def test_document_compares_the_original_scanned_bytes_even_without_secret_keys(self):
        self.clean()
        (self.project / "config").mkdir()
        (self.project / "settings.toml").write_bytes(ASSIGNMENT)
        (self.project / "config/local.yml").write_bytes(b"port: 1234\n")
        for name, trigger in (("settings.toml", "check.json"), (".env", "check.json"),
                              ("config/local.yml", ".write-lock")):
            with self.subTest(file=name):
                self.assert_change_stops_publication("document", name, trigger)

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "ReportLab is required to draw the preview.")
    def test_preview_compares_settings_under_the_lock(self):
        self.clean(choose=False)
        (self.project / "settings.toml").write_bytes(ASSIGNMENT)
        self.assert_change_stops_publication("preview", "settings.toml")

    def test_translation_and_confirmation_compare_settings_under_the_lock(self):
        self.clean()
        self.choose("both")
        (self.project / ".env.production").write_bytes(ASSIGNMENT)
        with self.subTest(command="translate"):
            self.assert_change_stops_publication("translate", ".env.production")
        self.success("translate", flags=("--language", "ar"))
        shutil.copyfile(FIXTURES / "corner-bakery-translation-ar.json", self.output / "translation-ar.json")
        with self.subTest(command="confirm-translation"):
            self.assert_change_stops_publication("confirm-translation", ".env.production")

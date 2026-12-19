"""Try a first-page choice that lands while a translation command is running."""

import json
import os
import shutil
import subprocess
import sys

from checkflow_case import CLI, FIXTURES, ROOT, snapshot
from test_project_document import CLIENT, DOCUMENT_DETAILS, PREPARER
from test_release_round_merged import FRESH, SKIPPED, MergedCase


# Runs the real command and watches which files it opens. The command first looks for a
# saved first page and finds none, then opens the check file. At that moment a real
# `choose` runs to its end in a second process, and the command carries on.
CHOOSE_LANDS_MID_COMMAND = """
import json
import os
import runpy
import subprocess
import sys

script, choose = sys.argv[1], json.loads(sys.argv[2])
sys.argv = [script, *sys.argv[3:]]
sys.path.insert(0, os.path.dirname(script))
landed = []

def land_choice(event, args):
    if event != "open" or landed or not isinstance(args[0], (str, os.PathLike)):
        return
    opened = os.fspath(args[0])
    if isinstance(opened, str) and opened.replace(os.sep, "/").endswith("docs/checkflow/check.json"):
        landed.append(opened)
        subprocess.run(choose, check=True, capture_output=True)

sys.addaudithook(land_choice)
runpy.run_path(script, run_name="__main__")
"""
ARABIC = ("--language", "ar")
CHOICE = ("--language", "both", "--client", CLIENT, *DOCUMENT_DETAILS)
RETRY = "chosen while this command was running"
ENVIRONMENT = {**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": ""}


class TranslationOverlapTests(MergedCase):
    def merged_without_a_cover(self, first_release, second_release):
        self.merge(*self.two_checks(first_release, second_release))
        self.record_owner_decisions()
        self.assertFalse((self.output / "first-page.json").exists())

    def after_choose_alone(self, name="chosen"):
        """What the project holds when choose runs on its own: the refused command may add nothing."""
        twin = self.scratch / name
        shutil.copytree(self.project, twin)
        self.success("choose", project=twin, flags=CHOICE)
        return snapshot(twin)

    def run_while_choose_lands(self, command):
        choose = [sys.executable, "-B", str(CLI), "choose", str(self.project), *CHOICE]
        return subprocess.run(
            [sys.executable, "-B", "-c", CHOOSE_LANDS_MID_COMMAND, str(CLI), json.dumps(choose),
             command, str(self.project), *ARABIC],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30, env=ENVIRONMENT,
        )

    def assert_refused_to_retry(self, run, expected):
        message = run.stdout + run.stderr
        self.assertNotIn("Traceback", message)
        self.assertNotEqual(run.returncode, 0, message)
        self.assertRegex(message, r"^1\. [^\r\n]+\n\Z")
        self.assertIn(RETRY, message)
        self.assertTrue((self.output / "first-page.json").exists(), "The choice did not land during the command.")
        self.assertEqual(snapshot(self.project), expected, "The refused command wrote something.")

    def draft_for_the_chosen_cover(self):
        """A filled draft with exactly the rows this chosen cover asks for while the check is Not clean.

        No command hands these rows out while the check is Not clean, so they are kept as a
        fixed list. Their Arabic text comes from the bakery's translation fixture.
        """
        sources = json.loads((FIXTURES / "corner-bakery-chosen-cover-sources.json").read_text(encoding="utf-8"))
        fixture = json.loads((FIXTURES / "corner-bakery-translation-ar.json").read_text(encoding="utf-8"))
        translated = {row["source"]: row["text"] for row in fixture["rows"]}
        self.assertIn(CLIENT, sources)
        self.assertIn(PREPARER, sources)
        draft = {"language": "ar", "confirmed": False, "confirmed_digest": "",
                 "rows": [{"source": source, "text": translated[source]} for source in sources]}
        return json.dumps(draft, ensure_ascii=False)

    def test_translate_refuses_when_a_choice_lands_and_the_release_check_was_skipped(self):
        self.merged_without_a_cover(FRESH, SKIPPED)
        expected = self.after_choose_alone()
        self.assert_refused_to_retry(self.run_while_choose_lands("translate"), expected)
        self.assertFalse((self.output / "translation-ar.json").exists())
        self.refuse("translate", "Not clean", flags=ARABIC)

    def test_a_refused_translate_keeps_the_draft_made_before_the_choice(self):
        self.merged_without_a_cover(FRESH, SKIPPED)
        self.success("translate", flags=ARABIC)
        draft = self.output / "translation-ar.json"
        kept = draft.read_bytes()
        expected = self.after_choose_alone()
        self.assert_refused_to_retry(self.run_while_choose_lands("translate"), expected)
        self.assertEqual(draft.read_bytes(), kept)

    def test_confirmation_refuses_when_a_choice_lands_and_keeps_the_existing_draft(self):
        self.merged_without_a_cover(FRESH, SKIPPED)
        draft = self.output / "translation-ar.json"
        draft.write_text(self.draft_for_the_chosen_cover(), encoding="utf-8")
        kept = draft.read_bytes()
        expected = self.after_choose_alone()
        self.assert_refused_to_retry(self.run_while_choose_lands("confirm-translation"), expected)
        self.assertEqual(draft.read_bytes(), kept)
        self.assertFalse(json.loads(kept)["confirmed"])
        self.refuse("confirm-translation", "Not clean", flags=ARABIC)

    def test_a_missing_checker_file_gives_a_refusal_not_a_crash_when_a_choice_lands(self):
        for missing in ("second-check.json", "check.before-merge-2.json"):
            with self.subTest(missing=missing):
                shutil.rmtree(self.project)
                self.project.mkdir()
                self.merge(*self.two_checks(FRESH, FRESH))
                (self.output / missing).rename(self.scratch / f"removed-{missing}")
                expected = self.after_choose_alone(f"chosen-without-{missing}")
                self.assert_refused_to_retry(self.run_while_choose_lands("translate"), expected)
                self.assertFalse((self.output / "translation-ar.json").exists())
                self.refuse("translate", missing, flags=ARABIC)

    def test_the_retry_after_a_landed_choice_translates_a_clean_check(self):
        self.merged_without_a_cover(FRESH, FRESH)
        expected = self.after_choose_alone()
        self.assert_refused_to_retry(self.run_while_choose_lands("translate"), expected)
        self.success("translate", flags=ARABIC)
        rows = json.loads((self.output / "translation-ar.json").read_text(encoding="utf-8"))["rows"]
        self.assertIn(CLIENT, [row["source"] for row in rows])

    def test_a_draft_before_any_choice_is_still_written(self):
        self.merged_without_a_cover(FRESH, SKIPPED)
        self.success("translate", flags=ARABIC)
        rows = json.loads((self.output / "translation-ar.json").read_text(encoding="utf-8"))["rows"]
        self.assertNotIn(CLIENT, [row["source"] for row in rows])

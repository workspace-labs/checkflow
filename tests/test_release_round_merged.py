"""Try the release identity round rule on a check merged from two checkers."""

from copy import deepcopy
import importlib.util
import json
import shutil
import unittest

from checkflow_case import RELEASE_IDENTITY, snapshot
from test_project_document import DocumentCase


RESULT_ORDER = ("does not apply", "pass", "fail")
STALE = ("is from round 1 in one of the two merged checks, and this is round 2. "
         "Run next-round, then try it again.")


def release(content):
    return next(row for row in content["checks"] if row["check"] == RELEASE_IDENTITY)


class MergedCase(DocumentCase):
    """The clean bakery is in round 2. A checker who skipped the retry still has round 1."""

    def two_checks(self, first_release, second_release):
        self.clean(choose=False)
        first = self.read_current()
        self.dates, first["dates"] = first["dates"], []
        for row in first["changes"]:
            row.update(decision="not decided", done=False)
        second = deepcopy(first)
        for row in second["checks"]:
            row["reason"] = "A separate check confirmed this result in the fixture."
        release(first).update(first_release)
        release(second).update(second_release)
        return first, second

    def merge(self, first, second):
        self.write_current(first)
        (self.output / "second-check.json").write_text(json.dumps(second), encoding="utf-8")
        self.success("merge")

    def merge_as_0_4_1_saved_it(self, first, second):
        """Before 0.4.2 the merged row kept the winning row's round: the worse result, or the first on a tie."""
        self.merge(first, second)
        left, right = release(first), release(second)
        winner = right if RESULT_ORDER.index(right["result"]) > RESULT_ORDER.index(left["result"]) else left
        merged = self.read_current()
        release(merged)["round"] = winner["round"]
        self.write_current(merged)
        return winner["round"]

    def record_owner_decisions(self):
        current = self.read_current()
        current["dates"] = self.dates
        for row in current["changes"]:
            row.update(decision="keep" if row["kind"] == "different" else "fix back", done=True)
        self.write_current(current)

    def verdict(self):
        report = self.report.read_text(encoding="utf-8")
        return report.partition("## Verdict\n")[2].partition("\n## ")[0].strip()

    def release_line(self):
        report = self.report.read_text(encoding="utf-8")
        return next(line for line in report.splitlines() if RELEASE_IDENTITY in line and line.startswith("- **"))


FRESH = {"result": "pass", "round": 2}
SKIPPED = {"result": "pass", "round": 1}
SKIPPED_NOT_APPLICABLE = {"result": "does not apply", "round": 1,
                          "reason": "No runnable copy was planned when this was last looked at."}
OLD_MERGES = (
    ("second checker skipped", FRESH, SKIPPED, 2),
    ("first checker skipped", SKIPPED, FRESH, 1),
    ("first skipped with does not apply, second passed fresh", SKIPPED_NOT_APPLICABLE, FRESH, 2),
)


class MergedReleaseRoundTests(MergedCase):
    def test_a_merge_saved_before_0_4_2_cannot_hide_a_checker_who_skipped_the_release_check(self):
        for label, first_release, second_release, saved_round in OLD_MERGES:
            with self.subTest(label):
                shutil.rmtree(self.project)
                self.project.mkdir()
                first, second = self.two_checks(first_release, second_release)
                self.assertEqual(self.merge_as_0_4_1_saved_it(first, second), saved_round)
                self.record_owner_decisions()
                before = snapshot(self.output)
                self.success("report")
                verdict = self.verdict()
                self.assertTrue(verdict.startswith("Not clean"), verdict)
                self.assertIn(f"- The check '{RELEASE_IDENTITY}' {STALE}", verdict)
                self.assertEqual(len(verdict.splitlines()), 3, "The skipped release check is the only gap.")
                self.assertIn(f"{RELEASE_IDENTITY} · round 1", self.release_line())
                after = snapshot(self.output)
                after.pop("full-check.md")
                self.assertEqual(after, before, "The report changed the check, an archive or the second check.")
                self.assertEqual(release(self.read_current())["round"], saved_round)

    def test_a_new_merge_saves_the_older_round_and_stays_not_clean(self):
        for label, first_release, second_release, _ in OLD_MERGES:
            with self.subTest(label):
                shutil.rmtree(self.project)
                self.project.mkdir()
                self.merge(*self.two_checks(first_release, second_release))
                self.assertEqual(release(self.read_current())["round"], 1)
                self.record_owner_decisions()
                self.success("report")
                self.assertIn(STALE, self.verdict())

    def test_retrying_in_the_merged_file_alone_does_not_clear_the_gap(self):
        self.merge(*self.two_checks(FRESH, SKIPPED))
        self.record_owner_decisions()
        merged = self.read_current()
        release(merged)["round"] = 2
        self.write_current(merged)
        self.success("report")
        self.assertIn(STALE, self.verdict())

    def test_a_new_round_recovers_after_a_fresh_release_check(self):
        first, second = self.two_checks(FRESH, SKIPPED)
        self.merge_as_0_4_1_saved_it(first, second)
        self.record_owner_decisions()
        self.success("next-round")
        self.assertEqual(self.read_current()["project"]["checkers"], 1)
        self.success("report")
        self.assertIn("is from round 2. Try it again in round 3.", self.verdict())
        self.retry_release_check()
        self.success("report")
        self.assertEqual(self.verdict(), "Clean")

    def test_two_checkers_who_both_retried_are_clean(self):
        first, second = self.two_checks(FRESH, FRESH)
        self.assertEqual(self.merge_as_0_4_1_saved_it(first, second), 2)
        self.record_owner_decisions()
        self.success("report")
        self.assertEqual(self.verdict().splitlines()[0], "Clean")
        self.assertIn(f"{RELEASE_IDENTITY} · round 2", self.release_line())

    def test_a_merged_check_without_its_second_check_cannot_be_reported(self):
        first, second = self.two_checks(FRESH, FRESH)
        self.merge_as_0_4_1_saved_it(first, second)
        self.record_owner_decisions()
        (self.output / "second-check.json").rename(self.scratch / "removed-second-check.json")
        self.refuse("report", "second-check.json")


@unittest.skipUnless(importlib.util.find_spec("reportlab"), "ReportLab is required to draw the documents.")
@unittest.skipUnless(shutil.which("pdftotext"), "pdftotext is required to read the rendered PDF text.")
class MergedReleaseRoundDocumentTests(MergedCase):
    arabic = ("--language", "ar")

    def old_merge(self, first_release, second_release, language):
        first, second = self.two_checks(first_release, second_release)
        self.merge_as_0_4_1_saved_it(first, second)
        self.record_owner_decisions()
        self.choose(language)

    def cover(self):
        self.success("preview")
        return " ".join(self.pdf_pages("first-page-preview"))

    def test_no_final_cover_and_no_delivery_while_a_checker_skipped_the_release_check(self):
        for label, first_release, second_release, _ in OLD_MERGES:
            with self.subTest(label):
                shutil.rmtree(self.project)
                self.project.mkdir()
                self.old_merge(first_release, second_release, "both")
                self.assertNotRegex(self.cover(), r"\bFinal\b")
                self.refuse("document", "Not clean")
                self.refuse("translate", "Not clean", flags=self.arabic)
                self.refuse("confirm-translation", "Not clean", flags=self.arabic)
                self.assertFalse(list(self.output.glob("*document*")))
                self.assertFalse((self.output / "translation-ar.json").exists())

    def test_delivery_never_reads_a_merged_check_without_its_second_check(self):
        self.old_merge(FRESH, FRESH, "en")
        (self.output / "second-check.json").rename(self.scratch / "removed-second-check.json")
        self.refuse("document", "second-check.json")
        self.assertNotRegex(self.cover(), r"\bFinal\b")

    def test_two_checkers_who_both_retried_get_the_final_documents(self):
        self.old_merge(FRESH, FRESH, "en")
        self.assertRegex(self.cover(), r"\bFinal\b")
        self.success("document")
        for name in ("project-document", "technical-document"):
            self.assertTrue((self.output / f"{name}.pdf").read_bytes().startswith(b"%PDF"))
        self.assertIn("Final", " ".join(self.pdf_pages("project-document")[:1]))

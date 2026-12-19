"""Read old Secrets check names through the public commands."""

import importlib.util
import json
import shutil
import unittest

from checkflow_case import FIXTURES, snapshot
from clean_bakery import CLIENT
from test_project_document import DocumentCase


OLD = "Settings come from the environment, and the example settings file holds names only"
NEW = "Settings come from the sources the project documents, and no example holds a real secret"


def settings(data):
    return next(row for row in data["checks"] if row["check"] in (OLD, NEW))


class SettingsCheckTests(DocumentCase):
    def older_check(self):
        data = self.finished_answer()
        settings(data)["check"] = OLD
        self.write_current(data)
        return data

    def test_start_has_only_the_new_name(self):
        data = self.start_bakery()
        self.assertEqual([(row["group"], row["check"]) for row in data["checks"]
                          if row["check"] in (OLD, NEW)], [("Secrets", NEW)])

    def test_read_old_check_and_archive_exact_bytes_on_next_round(self):
        data = self.older_check()
        original = self.current.read_bytes()
        before = snapshot(self.project)
        self.success("check")
        self.assertEqual(snapshot(self.project), before)
        self.success("report")
        self.assertEqual(snapshot(self.project, exclude=("docs/checkflow/full-check.md",)), before)
        report = self.report.read_text(encoding="utf-8")
        self.assertIn(NEW, report)
        self.assertNotIn(OLD, report)
        self.success("next-round")
        self.assertEqual((self.output / "check.round-1.json").read_bytes(), original)
        settings(data)["check"] = NEW
        self.assertEqual(self.read_current()["checks"], data["checks"])

    def merge_old_checks(self):
        second = self.older_check()
        original = self.current.read_bytes()
        settings(second).update(result="fail", reason="The guide omits a setting.")
        other = self.output / "second-check.json"
        other.write_text(json.dumps(second, indent=4), encoding="utf-8")
        supplied = other.read_bytes()
        self.success("merge")
        archive = self.output / "check.before-merge-1.json"
        self.assertEqual(archive.read_bytes(), original)
        self.assertEqual(other.read_bytes(), supplied)
        return archive, other

    def test_merge_and_report_old_contributions(self):
        self.merge_old_checks()
        before = snapshot(self.output)
        self.success("report")
        self.assertEqual(snapshot(self.output, exclude=("full-check.md",)), before)
        self.assertEqual(settings(self.read_current())["check"], NEW)
        report = self.report.read_text(encoding="utf-8")
        self.assertIn(f"**fail** · {NEW} · Checkers disagreed", report)
        self.assertNotIn(OLD, report)

    def test_old_problem_link_preserves_owner_decision(self):
        self.clean()
        data = self.read_current()
        settings(data).update(check=OLD, result="fail", reason="One setting is missing.")
        data["problems"].append({"id": "P2", "group": "Secrets", "check": OLD,
                                 "line": "One setting is missing.", "state": "still open",
                                 "accepted": "The owner will document it tomorrow."})
        self.write_current(data)
        self.success("check")
        self.success("report")
        report = self.report.read_text(encoding="utf-8")
        self.assertIn("Clean, with 1 problem accepted by the owner", report)
        self.assertIn(f"**fail** · {NEW}", report)
        self.success("next-round")
        data["problems"][-1]["check"] = NEW
        self.assertEqual(self.read_current()["problems"], data["problems"])

    def test_choose_updates_only_identifiers_and_requested_details(self):
        data = self.older_check()
        settings(data).update(result="fail", reason=OLD)
        data["problems"].append({"id": "P99", "group": "Secrets", "check": OLD,
                                 "line": "Missing example.", "state": "still open"})
        self.write_current(data)
        self.choose("both")
        data["project"].update(client=CLIENT, language="both")
        settings(data)["check"] = NEW
        data["problems"][-1]["check"] = NEW
        self.assertEqual(self.read_current(), data)
        saved = self.current.read_bytes()
        self.choose("both")
        self.assertEqual(self.current.read_bytes(), saved)

    def test_both_names_refuse_before_any_output(self):
        data = self.older_check()
        data["checks"].append(dict(settings(data), check=NEW))
        self.write_current(data)
        flags = {"choose": ("--language", "en", "--client", CLIENT),
                 "translate": ("--language", "ar"), "confirm-translation": ("--language", "ar")}
        for command in ("check", "report", "next-round", "merge", "preview", "document",
                        "translate", "confirm-translation", "choose"):
            with self.subTest(command=command):
                self.refuse(command, "settings check", flags=flags.get(command, ()))

    def test_mixed_names_in_a_check_and_its_link_refuse(self):
        data = self.older_check()
        settings(data)["result"] = "fail"
        data["problems"].append({"id": "P99", "group": "Secrets", "check": NEW,
                                 "line": "Missing setting.", "state": "still open"})
        self.write_current(data)
        self.refuse("choose", "settings check", flags=("--language", "en", "--client", CLIENT))

    def test_ambiguous_contribution_cannot_fall_back_to_a_partial_preview(self):
        for path in self.merge_old_checks():
            original = path.read_bytes()
            data = json.loads(original)
            data["checks"].append(dict(settings(data), check=NEW))
            path.write_text(json.dumps(data), encoding="utf-8")
            for command in ("report", "preview", "translate"):
                with self.subTest(file=path.name, command=command):
                    flags = ("--language", "ar") if command == "translate" else ()
                    self.refuse(command, path.name, "settings check", flags=flags)
            path.write_bytes(original)

    def test_translation_and_confirmation_match_for_both_names(self):
        self.clean()
        self.choose("both")
        data = self.read_current()
        draft = self.output / "translation-ar.json"
        fixture = json.loads((FIXTURES / "corner-bakery-translation-ar.json").read_text(encoding="utf-8"))
        words = {row["source"]: row["text"] for row in fixture["rows"]}
        approvals = []
        for name in (OLD, NEW):
            settings(data)["check"] = name
            self.write_current(data)
            self.success("translate", flags=("--language", "ar"))
            content = json.loads(draft.read_bytes())
            for row in content["rows"]:
                row["text"] = words[row["source"]]
            draft.write_text(json.dumps(content), encoding="utf-8")
            self.success("confirm-translation", flags=("--language", "ar"))
            approvals.append(draft.read_bytes())
            self.assertEqual(self.read_current(), data)
        self.assertTrue(json.loads(approvals[0])["confirmed"])
        self.assertEqual(*approvals)

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "ReportLab is required to draw.")
    def test_preview_and_both_documents_match_for_both_names(self):
        self.clean()
        data = self.read_current()
        copies = []
        for name in (OLD, NEW):
            settings(data)["check"] = name
            self.write_current(data)
            original = self.current.read_bytes()
            self.success("preview")
            self.success("document")
            self.assertEqual(self.current.read_bytes(), original)
            rendered = []
            for stem in ("project-document", "technical-document"):
                html = (self.output / (stem + ".html")).read_bytes()
                self.assertNotIn(OLD.encode(), html)
                self.assertNotIn(NEW.encode(), html)
                rendered.append(html)
            for stem in ("first-page-preview", "project-document", "technical-document"):
                self.assertTrue((self.output / (stem + ".pdf")).read_bytes().startswith(b"%PDF"))
                if shutil.which("pdftotext"):
                    rendered.append(self.pdf_pages(stem))
            copies.append(rendered)
        self.assertEqual(*copies)

"""Check the owner's and client's different views of IT points through the CLI."""

from hashlib import sha256
import importlib.util
import json
import os
import subprocess
import sys
import unittest

from checkflow_case import CLI, FIXTURES, ROOT, snapshot
from test_it_points import BROWSER, STAMP, TRACKING, WAITING, it_rows
from test_project_document import DocumentCase, DocumentHtml


APPROVED = "Which browser? Edge only."
BUILT = "Staff can also use a second browser."
ARABIC = ("--language", "ar")
TRANSLATED = {APPROVED: "أي متصفح؟ إيدج فقط.", BUILT: "يمكن للموظفين استخدام متصفح آخر أيضًا."}
DRAWS = unittest.skipUnless(importlib.util.find_spec("reportlab"), "ReportLab is required to draw.")

# The rendering is complete when the writer starts taking the lock. Change only
# the project input there, before the command compares its source bytes again.
EDIT_AT_PUBLICATION = """
from pathlib import Path
import runpy
import sys

script, project = sys.argv[1:]
sys.argv = [script, "document", project]
sys.path.insert(0, str(Path(script).parent))
lock = Path(project) / "docs/checkflow/.write-lock"
edits = []

def edit(event, args):
    if event == "open" and not edits and args[0] == str(lock):
        edits.append(args[0])  # Some interpreters report the same open twice.
        with (Path(project) / "docs/it.md").open("a", encoding="utf-8") as file:
            file.write("## Browser\\n- **Browser?** Edge.\\n")

sys.addaudithook(edit)
runpy.run_path(script, run_name="__main__")
"""


class ITDocumentTests(DocumentCase):
    # SHA-256 of the original CLI files at 4b467b2 with DocumentCase.clean().
    def test_no_it_preserves_check_and_report_bytes(self):
        self.clean()
        self.success("report")
        self.assertEqual(sha256(self.current.read_bytes()).hexdigest(),
                         "8a25e912d91b6d1ce3820f625790d3136fe5edca325ca4c1c77a047a36e51938")
        self.assertEqual(sha256(self.report.read_bytes()).hexdigest(),
                         "82d62ee1bc7999adb01a9cf58f8e404ad2765a46158d580196604d3a1016a8e9")

    @DRAWS
    def test_no_it_preserves_both_html_files_byte_for_byte(self):
        self.clean()
        self.success("document")
        for name, expected in (
            ("project-document.html", "41e4c27588397b976ef44ac62623f31832caa9a28c32287b327735176e48b2d2"),
            ("technical-document.html", "3465008b1c7c679e6113e5bc6c5899ed78a8452c239aad5a5ecd9eb464bdcc43"),
        ):
            with self.subTest(file=name):
                self.assertEqual(sha256((self.output / name).read_bytes()).hexdigest(), expected)

    def prepare_rules(self, *, keep=False):
        self.clean()
        self.prd.with_name("it.md").write_text(
            f"# IT\n{STAMP}\n\n{BROWSER}## Servers\n- **Where?** Private rack.\n"
            + TRACKING + "No requests.\n", encoding="utf-8")
        self.success("next-round")
        data = self.retry_release_check()
        rules = it_rows(data)
        self.assertEqual([row["id"] for row in rules], ["I1", "I2"])
        for row in rules:
            row.update(mark="covered", proof=f"Private evidence for {row['id']}.")
        if keep:
            rules[0]["mark"] = "changed"
            data["changes"].append({"id": "C3", "kind": "different", "point": "I1",
                                    "what": BUILT, "decision": "keep", "done": True})
        self.write_current(data)
        self.success("check")

    def assert_client(self, kept):
        markup = self.html_text()
        parsed = DocumentHtml(markup)
        body = " ".join(parsed.body)
        for text in ("I1", "I2", "Edge only", "Private rack", "Private evidence"):
            self.assertNotIn(text, body)
        asked = markup.count('data-label="What you asked for"')
        excluded = markup.count('data-label="Agreed exclusion"')
        self.assertEqual((asked, excluded), (11, 1))
        self.assertIn(f"<dt>{asked + excluded}</dt><dd>approved points</dd>", markup)
        self.assertIn(f"<dt>{kept}</dt><dd>changes kept</dd>", markup)
        self.assertIn('data-label="Point"><span>M3</span>', markup)
        if kept == 2:
            self.assertIn("C3 — " + BUILT, " ".join(parsed.sections[3]))

    @DRAWS
    def test_covered_it_rules_do_not_reach_client_or_translation(self):
        self.prepare_rules()
        self.success("document")
        self.assert_client(1)
        self.success("translate", flags=ARABIC)
        draft = (self.output / "translation-ar.json").read_text(encoding="utf-8")
        for text in ("Edge only", "Private rack", "Private evidence"):
            self.assertNotIn(text, draft)

    def prepare_translation(self):
        self.prepare_rules(keep=True)
        self.choose("both")
        self.success("translate", flags=ARABIC)
        path = self.output / "translation-ar.json"
        draft = json.loads(path.read_text(encoding="utf-8"))
        fixture = json.loads((FIXTURES / "corner-bakery-translation-ar.json").read_text(encoding="utf-8"))
        translations = {row["source"]: row["text"] for row in fixture["rows"]}
        translations.update(TRANSLATED)
        self.assertCountEqual([row["source"] for row in draft["rows"]], list(translations))
        for row in draft["rows"]:
            row["text"] = translations[row["source"]]
        path.write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        self.success("confirm-translation", flags=ARABIC)

    def test_only_the_kept_rule_and_description_join_the_translation(self):
        self.prepare_translation()
        self.assertTrue(json.loads((self.output / "translation-ar.json").read_text(encoding="utf-8"))["confirmed"])

    def test_waiting_request_and_proof_stay_out_of_preview_translation(self):
        self.clean(choose=False)
        self.prd.with_name("it.md").write_text(f"# IT\n{STAMP}\n\n{TRACKING}{WAITING}\n", encoding="utf-8")
        self.success("next-round")
        data = self.retry_release_check()
        self.assertEqual([row["id"] for row in it_rows(data)], ["R1"])
        it_rows(data)[0].update(mark="missing", proof="Private request proof.")
        self.write_current(data)
        self.success("translate", flags=ARABIC)
        draft = (self.output / "translation-ar.json").read_text(encoding="utf-8")
        self.assertNotIn("Try login", draft)
        self.assertNotIn("Private request proof", draft)

    @DRAWS
    def test_kept_description_and_count_survive_but_only_technical_shows_rule(self):
        self.prepare_translation()
        self.success("document")
        self.assert_client(2)
        for suffix, wording, description in (("", APPROVED, BUILT), ("-ar", TRANSLATED[APPROVED], TRANSLATED[BUILT])):
            with self.subTest(language=suffix or "en"):
                for stem in ("project-document", "technical-document"):
                    path = self.output / (stem + suffix)
                    self.assertTrue(path.with_suffix(".pdf").read_bytes().startswith(b"%PDF"))
                    parsed = DocumentHtml(path.with_suffix(".html").read_text(encoding="utf-8"))
                    body = " ".join(parsed.body)
                    self.assertIn(description, body)
                    self.assertNotIn("Private evidence", body)
                    self.assertNotIn("Private rack", body)
                    if stem == "project-document":
                        self.assertNotIn(wording, body)
                        self.assertNotIn("I1", body)
                        self.assertIn("C3 — " + description, " ".join(parsed.sections[3]))
                    else:
                        self.assertIn("C3 I1 " + wording, " ".join(parsed.sections[2]))

    @DRAWS
    def test_it_edit_during_document_refuses_publication_without_writes(self):
        self.clean()
        it = self.prd.with_name("it.md")
        before = f"# IT\n{STAMP}\n\n## At a glance\n- Answered by: IT\n"
        it.write_text(before, encoding="utf-8")
        saved = snapshot(self.project, exclude=("docs/it.md",))
        run = subprocess.run(
            [sys.executable, "-B", "-c", EDIT_AT_PUBLICATION, str(CLI), str(self.project)],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": ""},
        )
        self.assertEqual(it.read_text(encoding="utf-8"), before + "## Browser\n- **Browser?** Edge.\n")
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertEqual(run.stdout + run.stderr,
                         "1. Read the latest check, documents and first page, then try again.\n")
        self.assertEqual(snapshot(self.project, exclude=("docs/it.md",)), saved)

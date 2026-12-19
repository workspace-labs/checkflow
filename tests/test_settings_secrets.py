"""Exercise known settings values through the public commands on disposable bakeries."""

import importlib.util
import json
import shutil
import unittest

from clean_bakery import replace_once
from test_project_document import DocumentCase


SOURCES = (
    ("settings.toml", '[mail]\napi_key = "{}"', "tk_live_9f8e7d6c5b"),
    ("config/local.yaml", "db_password: {}", "s3cretPass99"),
    ("config/secrets.json", '{{"mail": {{"apiKey": "{}"}}}}', "Zx9$kq71Lm"),
    ("app.ini", "[auth]\ntoken = {}", "abc12345xyz"),
    (".env.production", "API_KEY={}", "prod_key_44aa55bb"),
)
EXAMPLE = 'api_key = "your-key-here"'
COMMANDS = ("check", "report", "next-round", "document")
COMPOSE = "services:\n  db:\n    image: postgres\n    environment:\n      "
COMPOSE_REFERENCE = COMPOSE + "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}\n"
REFERENCES = ("$DB_PASSWORD", "${DB_PASSWORD}", "%DB_PASSWORD%", "<db-password>")
MIXED = (
    ("config/app.yaml", 'password: $DB_PASSWORD\ntoken: "${{DB_PASSWORD}}"\n'
     "db_password: '%DB_PASSWORD%'\nsecret: <db-password>\napiKey: {}", "mixedYaml735"),
    ("config/app.json", '{{"db": {{"password":"$DB_PASSWORD","token":"${{DB_PASSWORD}}",'
     '"db_password":"%DB_PASSWORD%","secret":"<db-password>","apiKey":"{}"}}}}', "mixedJson735"),
)
LIST_ITEMS = (
    ("docker-compose.yml", COMPOSE + "- LIST_PASSWORD={}", "listS3cret99"),
    ("compose.yaml", COMPOSE + "- LIST_PASSWORD: {}", "listColon732"),
    ("config/compose.yml", COMPOSE + '- "LIST_PASSWORD={}" # database', "listQuoted732"),
)


class SettingsCase(DocumentCase):
    def assert_secret_refused(self, project, command, value, *fragments):
        message = self.refusal(command, "secret", *fragments, project=project)
        self.assertRegex(message, r"^1\. [^\r\n]+\n\Z")
        self.assertNotIn(value, message)

    def try_sources(self, field, commands, sources=SOURCES):
        self.clean()
        for filename, template, value in sources:
            for command in commands:
                with self.subTest(source=filename, command=command):
                    # A separate copy per try keeps even an unexpected write out of the next case.
                    project = self.scratch / command / filename
                    ignored = (".env", "checkflow") if command == "start" else (".env",)
                    shutil.copytree(self.project, project, ignore=shutil.ignore_patterns(*ignored))
                    setting = project / filename
                    setting.parent.mkdir(exist_ok=True)
                    setting.write_text(template.format(value) + "\n", encoding="utf-8")
                    if field == "approved":
                        prd = project / "docs/prd.md"
                        replace_once(prd, "- **M1.** ", f"- **M1.** ({value}) ")
                        line = next(i for i, text in enumerate(prd.read_text(encoding="utf-8").splitlines(), 1)
                                    if value in text)
                        self.assert_secret_refused(project, command, value, "docs/prd.md", f"line {line}")
                    else:
                        data = self.read_current()
                        section = "points" if field == "proof" else "checks"
                        data[section][0][field] = f"Observed ({value})."
                        current = project / "docs/checkflow/check.json"
                        current.write_text(json.dumps(data), encoding="utf-8")
                        self.assert_secret_refused(project, command, value)


class SettingsPairTests(SettingsCase):
    def test_compose_reference_in_an_approved_point_at_start(self):
        self.copy_bakery()
        (self.project / "docker-compose.yml").write_text(COMPOSE_REFERENCE, encoding="utf-8")
        line = next(s for s in self.prd.read_text(encoding="utf-8").splitlines() if s.startswith("- **M1.**"))
        sentence = "The database password is supplied as ${POSTGRES_PASSWORD} at start."
        replace_once(self.prd, line, f"{line} {sentence}")
        self.assertEqual(self.success("start").stdout, "Check started.\n")
        self.assertIn(sentence, self.read_current()["points"][0]["text"])

    def test_compose_reference_in_a_finished_check_reason(self):
        self.clean()
        (self.project / "docker-compose.yml").write_text(COMPOSE_REFERENCE, encoding="utf-8")
        data = self.read_current()
        data["checks"][0]["reason"] = (
            "The compose file takes ${POSTGRES_PASSWORD} from the environment; no value is stored."
        )
        self.write_current(data)
        self.success("report")
        self.assertIn(r"${POSTGRES\_PASSWORD}", self.report.read_text(encoding="utf-8"))

    def test_reference_forms_in_line_and_json_settings(self):
        data = self.finished_answer()
        (self.project / "config").mkdir()
        for filename, template, value in MIXED:
            path = self.project / filename
            path.write_text(template.format(value), encoding="utf-8")
            for reference in REFERENCES:
                with self.subTest(source=filename, reference=reference):
                    data["points"][0]["proof"] = f"Read the example {reference}."
                    self.write_current(data)
                    self.success("check")
            path.unlink()

    def test_literal_beside_references_and_in_list_items_in_proof(self):
        self.try_sources("proof", (*COMMANDS, "preview"), MIXED + LIST_ITEMS)

    def test_literal_beside_references_and_in_list_items_in_reason(self):
        self.try_sources("reason", (*COMMANDS, "preview"), MIXED + LIST_ITEMS)

    def test_literal_beside_references_and_in_list_items_in_approved_line(self):
        self.try_sources("approved", ("start", *COMMANDS, "preview"), MIXED + LIST_ITEMS)

    def test_list_references_non_pairs_and_separate_names_are_ignored(self):
        data = self.finished_answer()
        (self.project / "docker-compose.yml").write_text(COMPOSE + """- LIST_PASSWORD=${DB_PASSWORD}
      - 'apiKey: <db-password>'
      - ordinaryList817
      - USER=ordinaryUser817
      - name: LIST_PASSWORD
        value: separateValue817
      - TOKEN: false
      - SECRET: 12345678
      -PASSWORD=missingSpace817
""", encoding="utf-8")
        data["checks"][0]["reason"] = (
            "${DB_PASSWORD} <db-password> ordinaryList817 ordinaryUser817 separateValue817 "
            "missingSpace817 TOKEN=false SECRET=12345678"
        )
        self.write_current(data)
        self.success("report")

    def test_list_uses_the_same_labels_and_short_value_rule(self):
        data = self.finished_answer()
        (self.project / "compose.yml").write_text(
            "environment: # local\n  - 'apiKey: rye'\n  - \"db-password\" = \"bun\"\n", encoding="utf-8"
        )
        data["points"][0]["proof"] = "rye and bun"
        self.write_current(data)
        self.success("check")
        for key, value in (("apiKey", "rye"), ("API_KEY", "rye"), ("db-password", "bun")):
            with self.subTest(key=key):
                data["points"][0]["proof"] = f"{key}: {value}"
                self.write_current(data)
                self.assert_secret_refused(self.project, "check", value)

    def test_complete_defaults_and_partial_references_stay_protected(self):
        data = self.finished_answer()
        for value in ("${DB_PASSWORD:-postgres}", "${DB_PASSWORD-other78}", "$DB_PASSWORD-suffix9"):
            with self.subTest(value=value):
                (self.project / "settings.toml").write_text(f'password = "{value}"\n', encoding="utf-8")
                data["checks"][0]["reason"] = f"Read {value}."
                self.write_current(data)
                self.assert_secret_refused(self.project, "report", value)

    def test_root_env_files_keep_the_existing_reference_rule(self):
        data = self.finished_answer()
        for name, reference in ((".env", "$FIRST_PASSWORD"), (".env.local", "${SECOND_PASSWORD}")):
            with self.subTest(source=name):
                (self.project / name).write_text(f"PASSWORD={reference}\n", encoding="utf-8")
                data["points"][0]["proof"] = f"Read {reference}."
                self.write_current(data)
                self.assert_secret_refused(self.project, "check", reference)


class SettingsSecretTests(SettingsCase):
    def test_distinctive_value_in_point_proof(self):
        self.try_sources("proof", COMMANDS)

    def test_distinctive_value_in_check_reason(self):
        self.try_sources("reason", COMMANDS)

    def test_distinctive_value_in_approved_point(self):
        self.try_sources("approved", ("start", *COMMANDS))

    def add_example(self):
        (self.project / "settings.example.toml").write_text(EXAMPLE + "\n", encoding="utf-8")

    def test_example_assignment_is_allowed_in_an_approved_point_at_start(self):
        self.copy_bakery()
        self.add_example()
        replace_once(self.prd, "- **M1.** ", f"- **M1.** `{EXAMPLE}` ")
        self.success("start")
        self.assertIn(EXAMPLE, self.read_current()["points"][0]["text"])

    def test_example_assignment_is_allowed_in_the_full_check(self):
        self.add_example()
        data = self.finished_answer()
        data["points"][0]["proof"] = f"Read the example `{EXAMPLE}`."
        self.write_current(data)
        self.success("check")
        self.success("report")
        self.assertIn(EXAMPLE.replace("_", r"\_"), self.report.read_text(encoding="utf-8"))
        self.success("next-round")

    def quote_in_trd(self, text):
        anchor = "- An email service sends one notice per order."
        replace_once(self.project / "docs/trd.md", anchor, f"{anchor}\n- Example: `{text}`.")

    def test_document_still_refuses_the_assignment_with_or_without_an_example_file(self):
        self.clean()
        self.quote_in_trd(EXAMPLE)
        self.assert_secret_refused(self.project, "document", "your-key-here", "docs/trd.md", "line ")
        self.add_example()
        self.assert_secret_refused(self.project, "document", "your-key-here", "docs/trd.md", "line ")

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "ReportLab is required to draw.")
    def test_bare_example_in_approved_text_reaches_the_technical_document(self):
        self.clean()
        self.add_example()
        self.quote_in_trd("your-key-here")
        self.success("document")
        self.assertIn(b"your-key-here", (self.output / "technical-document.html").read_bytes())

    def test_a_word_is_refused_only_in_its_named_field(self):
        (self.project / "settings.toml").write_text('password = "bread"\n', encoding="utf-8")
        data = self.finished_answer()
        self.success("check")
        self.success("report")
        self.assertIn("bread", self.report.read_text(encoding="utf-8"))
        data["points"][0]["proof"] = "password: bread"
        self.write_current(data)
        self.assert_secret_refused(self.project, "check", "bread")

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "ReportLab is required to draw.")
    def test_extra_settings_leave_both_html_documents_unchanged(self):
        self.clean()
        twin = self.scratch / "extra"
        shutil.copytree(self.project, twin)
        for filename, template, value in SOURCES:
            path = twin / filename
            path.parent.mkdir(exist_ok=True)
            path.write_text(template.format(value) + "\n", encoding="utf-8")
        self.success("document")
        self.success("document", project=twin)
        for name in ("project-document.html", "technical-document.html"):
            self.assertEqual((self.output / name).read_bytes(), (twin / "docs/checkflow" / name).read_bytes())

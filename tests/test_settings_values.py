"""CLI checks for settings syntax, labels and scalar boundaries."""

import json

from checkflow_case import CheckflowCase


class SettingsValueTests(CheckflowCase):
    def write_setting(self, name, text):
        path = self.project / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def proof(self, text):
        data = self.read_current()
        data["points"][0]["proof"] = text
        self.write_current(data)

    def assert_guard(self, command, value):
        message = self.refusal(command, "secret")
        self.assertRegex(message, r"^1\. [^\r\n]+\n\Z")
        self.assertNotIn(value, message)

    def test_short_values_need_the_original_or_normalized_label(self):
        self.finished_answer()
        self.write_setting("config/mail.CFG", """[auth]
    "apiKey" : 'rye'  ; setting
    'db-password' = "two words" # setting
    keys.private.key = dough
""")
        self.proof("rye, two words, dough. otherKey: rye")
        self.success("check")
        for name, value in (("apiKey", "rye"), ("API_KEY", "rye"), ("DB-PASSWORD", "two words"),
                            ("keys.private.key", "dough"), ("KEYS_PRIVATE_KEY", "dough")):
            with self.subTest(label=name):
                self.proof(f"{name}: {value}")
                self.assert_guard("check", value)

    def test_json_pairs_in_check_data_and_document_input(self):
        data = self.finished_answer()
        self.write_setting("settings.JSON", '{"mail":[{"apiKey":"rye"},{"dbPassword":"dough"}]}')
        for key, value in (("apiKey", "rye"), ("dbPassword", "dough")):
            for command in ("check", "document"):
                with self.subTest(command=command, key=key):
                    self.write_current({**data, key: value})
                    self.assert_guard(command, value)

    def test_only_a_string_on_a_secret_key_counts_in_json(self):
        self.finished_answer()
        self.write_setting("config/local.json", json.dumps({
            "apiKey": ["ignored74list", {"user": "ignored83parent"}],
            "secret": {"host": "ignored21table"}, "token": None, "password": True,
            "credentials": 175043, "privateKey": "ignored29line\nnext", "accessKey": "",
        }))
        for text in ("ignored74list ignored83parent ignored21table", 'privateKey: "ignored29line\nnext"',
                     "token: null", "password: true", "credentials: 175043"):
            with self.subTest(case=text[:4]):
                self.proof(text)
                self.success("check")

    def test_nested_json_decodes_strings_and_keeps_duplicate_keys(self):
        self.finished_answer()
        self.write_setting("config/nested.json", r'[{"a":[{"token":"first\u003745key","token":"second21key"}]}]')
        for value in ("first745key", "second21key"):
            with self.subTest(value_number=value[:1]):
                self.proof(f"Read {value}.")
                self.assert_guard("check", value)

    def test_quoted_scalar_is_still_a_string(self):
        self.finished_answer()
        self.write_setting("config/.env", "export TOKEN='12345678'\n")
        self.proof("token: 12345678")
        self.assert_guard("check", "12345678")

    def test_mixed_case_preserves_existing_secret_components(self):
        self.finished_answer()
        for key in ("pAsSwOrD", "Api_KeY", "My.PaSsCoDe", "mail-Token", "senderAPIKey"):
            with self.subTest(key=key):
                self.write_setting("config/settings.YAML", f"{key}: caseMatch35\n")
                self.proof("Tested caseMatch35.")
                self.assert_guard("check", "caseMatch35")

    def test_multiline_bodies_are_not_independent_settings(self):
        self.finished_answer()
        self.write_setting("config/local.yml", """notes: >-
  token: ignored71block
password: first73part
  more of the value
description: "an example
  token: ignored74quote
  at the end"
""")
        self.write_setting("config/local.toml", '''token = [
    "ignored72list",
]
''')
        self.write_setting(".env.test", "NOTES=first\\\ntoken=ignored75slash\n")
        self.proof("ignored71block first73part ignored72list ignored74quote ignored75slash")
        self.success("check")

    def test_a_section_after_an_assignment_does_not_hide_the_value(self):
        self.finished_answer()
        self.write_setting("config/app.INI", "token = fixture37key\n    [other]\nport = 80\n")
        self.proof("Tested fixture37key.")
        self.assert_guard("check", "fixture37key")

    def test_comments_tables_non_strings_and_continuations_are_not_settings(self):
        self.finished_answer()
        self.write_setting("settings.toml", '''[password]
name = "ignored01table"
# secret = "ignored02comment"
password = false
token = 12345678
access_key = [ "ignored03list" ]
private_key = { name = "ignored04table" }
secret = """ignored05part
token = ignored06part
"""
''')
        self.write_setting("config/local.YML", """secret: null
credentials: |
  token: ignored07part
passcode: ignored08part
  continued here
""")
        self.write_setting("config/.env.local", "TOKEN=ignored09part\\\ncontinued\n")
        for text in ("ignored01table ignored02comment ignored03list ignored04table ignored05part",
                     "ignored06part ignored07part ignored08part ignored09part\\",
                     "password: false", "token: 12345678", "secret: null"):
            with self.subTest(case=text[:4]):
                self.proof(text)
                self.success("check")

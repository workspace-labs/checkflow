"""Check that public wording and success feedback stay within scope."""

import hashlib
import json
import os
import re
import subprocess
import sys

from checkflow_case import ASSET, CLI, CheckflowCase, FIXTURES, ROOT, SKILL


class GuideTests(CheckflowCase):
    def test_readme_keeps_public_promises_and_names_real_commands(self):
        guide = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("/Users/", guide, "README contains a local home-directory path")
        lines = guide.splitlines()
        self.assertIn(
            "![checkflow: check a finished project before handover. A white box with a blue "
            "Handover band and a card on top: client points tried, fixes checked again, "
            "released copy checked]"
            "(media/checkflow-hero-v2.jpg)",
            lines,
            "README picture or alt text changed",
        )
        self.assertRegex(guide.lower(), r"\b(never deploys|does not deploy|will not deploy)\b")
        clean = guide.partition("\n## What Clean means\n")[2].partition("\n## ")[0]
        self.assertIn("found no gaps", clean)
        self.assertIn("There may still be bugs.", clean)
        self.assertIn("The tool cannot tell whether a proof is true.", " ".join(clean.split()))
        limits = guide.partition("\n## Limits\n")[2].partition("\n## ")[0]
        self.assertIn("other windows versions are not tested", limits.lower())

        help_text = subprocess.run(
            [sys.executable, str(CLI), "--help"], cwd=ROOT,
            encoding="utf-8", capture_output=True, check=True, timeout=15,
        ).stdout
        choices = re.search(r"\{([^}]+)\}", help_text)
        self.assertIsNotNone(choices, help_text)
        known = set(choices.group(1).split(","))
        used = set(re.findall(r"\bcheckflow\.py[ \t]+([^\s`]+)", guide)) - {"-h", "--help"}
        usage = guide.partition("\n## Use it\n")[2].partition("\n## ")[0]
        used.update(re.findall(r"(?m)^\|\s*`([\w-]+)[^`]*`\s*\|", usage))
        self.assertTrue(used)
        self.assertEqual(used - known, set(), "README commands missing from checkflow.py --help")

    def test_skill_records_the_after_release_check_separately(self):
        guide = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        before, heading, after = guide.partition("\n## After the release\n")
        self.assertTrue(heading, "SKILL.md needs an After the release section")
        self.assertRegex(before, r"(?m)^7\. ")
        section, next_heading, _ = after.partition("\n## Prepare the project and technical documents\n")
        self.assertTrue(next_heading, "The after-release section must precede document preparation")
        self.assertIn("`docs/checkflow/after-release.md`", section)
        self.assertIn("Checkflow never deploys or releases.", section)
        self.assertEqual(
            re.findall(r"(?m)^- `([^`]+)` ", section),
            ["Matches and works", "Does not match", "Does not work", "Could not check"],
        )
        with self.subTest(finding="F1"):
            trial = " ".join(section.partition("\n3. ")[2].partition("\n\n")[0].split())
            self.assertIn(
                "Ask the owner before any trial that would store data, send anything or charge "
                "a payment in the live system, or reach a real person, and try only what the "
                "owner approves within the limits above.",
                trial,
            )
            self.assertIn(
                "Without that approval, record `Could not check` and name the trial the owner "
                "must approve or run.",
                trial,
            )
        with self.subTest(finding="F2"):
            self.assertIn(
                "the project's check before release was Clean, including Clean with problems "
                "accepted by the owner.",
                " ".join(section.split()),
            )
        selection, fetch_step, comparison = section.partition("\n2. Get the copy the way a user gets it.")
        self.assertTrue(fetch_step, "The received copy is fetched in step 2")
        self.assertIn(
            "Settle which Clean round the owner chose for this target before fetching the copy.",
            " ".join(selection.split()),
        )
        self.assertIn(
            "Compare its identity with the value saved for this target in the selected round's `reason`.",
            " ".join(comparison.partition("\n3. ")[0].split()),
        )

    def test_second_check_resolves_release_identity_disagreements_before_merge(self):
        guide = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        step = " ".join(guide.partition("\n6. ")[2].partition("\n7. ")[0].split())
        before_merge, merge, _ = step.partition("Run `merge <project>`")
        self.assertTrue(merge, "Step 6 must run merge after resolving disagreements")
        self.assertIn("If a target is missing or its identities differ, pause.", before_merge)
        self.assertIn("Give each checker only the disputed target's name.", before_merge)
        self.assertIn(
            "Run `merge <project>` only after both checkers agree on the identity of every intended target.",
            step,
        )

    def test_skill_description_mentions_the_after_release_check(self):
        guide = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        line = guide.splitlines()[2]
        self.assertTrue(line.startswith("description: "))
        description = line.removeprefix("description: ").strip("'\"")
        self.assertTrue(description.startswith("Checkflow never deploys."))
        self.assertRegex(description.casefold(), r"\bafter (?:the owner releases|(?:the )?release)\b")

    def test_readme_names_the_after_release_check(self):
        guide = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("## After the release", guide.splitlines())

    def test_arabic_messages_stay_readable_with_windows_output_settings(self):
        script = (
            "import sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import checkflow\n"
            "def refuse(project, values):\n"
            "    print('\\u0645\\u0633\\u0648\\u062f\\u0629')\n"
            "    raise checkflow.Refusal('\\u064a\\u062a\\u062c\\u0627\\u0648\\u0632')\n"
            "checkflow.start = refuse\n"
            "sys.argv = ['checkflow.py', 'start', sys.argv[2]]\n"
            "raise SystemExit(checkflow.main())\n"
        )
        run = subprocess.run(
            [sys.executable, "-B", "-c", script, str(CLI.parent), str(self.project)],
            capture_output=True, timeout=15,
            env={**os.environ, "PYTHONUTF8": "0", "PYTHONPATH": "",
                 "PYTHONIOENCODING": "cp1252:backslashreplace"},
        )
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(run.stdout.decode("utf-8").strip(), "مسودة")
        self.assertEqual(run.stderr.decode("utf-8").strip(), "1. يتجاوز")

    def test_start_and_report_say_when_they_succeed(self):
        fresh = self.scratch / "fresh"
        self.copy_bakery(fresh)
        self.assertEqual(self.success("start", project=fresh).stdout, "Check started.\n")
        self.finished_answer()
        self.assertEqual(self.success("report").stdout, "Full check written.\n")

    def test_answer_key_and_guide_cover_the_named_checks(self):
        groups = json.loads((SKILL / "assets/checks/basic.json").read_text(encoding="utf-8"))
        guide = (SKILL / "references/project-checks.md").read_text(encoding="utf-8")
        names = [row["check"] for group in groups for row in group["checks"]]
        self.assertEqual(len(set(names)), 52)
        self.assertEqual(re.findall(r"^- \*\*(.+)\*\*$", guide, re.MULTILINE), names)
        # The ordered check names after the 0.4.2 settings check rename.
        self.assertEqual(
            hashlib.sha256("\n".join(names).encode("utf-8")).hexdigest(),
            "4b204fab6b0f333731599e5a46c35c88751f1db4ae01ea1a7021c0e379cf8acb",
        )
        key = json.loads((FIXTURES / "corner-bakery.expected.json").read_text(encoding="utf-8"))
        self.assertEqual(len({(row["group"], row["check"]) for row in key["checks"]}), 13)

    def test_six_updated_rules_agree_between_the_guides(self):
        groups = json.loads(ASSET.read_text(encoding="utf-8"))
        rows = {row["check"]: row for group in groups for row in group["checks"]}
        guide = (SKILL / "references/project-checks.md").read_text(encoding="utf-8")
        rules = [
            ("File uploads are limited by type and size", "how", "How to check it",
             ("every way the project takes in files", "server upload", "opening a file",
              "cable transfer", "accepted types and size limits")),
            ("Settings come from the sources the project documents, and no example holds a real secret",
             "how", "How to check it",
             ("a settings file in the project's own format (such as TOML)",
              "a harmless, usable example for a settings file",
              "no environment variable and no .env.example",
              "Mark fail if any example, tracked settings file or settings documentation "
              "contains a real credential or private value",
              "no example file", "setting names listed in an approved document or the guide")),
            ("A backup exists", "how", "How to check it",
             ("record counts only if", "dated after the last change to the shape of the saved data")),
            ("Errors are recorded, with no password or key in the record", "not_applicable",
             "When it does not apply",
             ("one person is the only user", "sees every error on screen",
              "no approved document requires an error record")),
            ("Someone is told when it fails, and a named person owns that", "not_applicable",
             "When it does not apply",
             ("duty to tell someone about a software failure", "lost device or a leak",
              "do not count as a duty to tell")),
            ("Users have a way to report a problem", "not_applicable",
             "When it does not apply", ("owner is the only user", "builds through AI agents")),
        ]
        for name, field, label, fragments in rules:
            with self.subTest(check=name):
                section = guide.split(f"- **{name}**\n", 1)[1].split("\n\n", 1)[0]
                guide_rule = next(
                    line.removeprefix(f"  - {label}. ") for line in section.splitlines()
                    if line.startswith(f"  - {label}. ")
                )
                self.assertEqual(guide_rule, rows[name][field])
                for fragment in fragments:
                    self.assertIn(fragment, guide_rule)

    def test_delivery_copy_check_uses_the_same_record_rule_in_both_guides(self):
        name = "The copy that will go live is the copy that was tested"
        groups = json.loads(ASSET.read_text(encoding="utf-8"))
        release = next(group for group in groups if group["group"] == "The release")
        rule = next(row["how"] for row in release["checks"] if row["check"] == name)
        guide = (SKILL / "references/project-checks.md").read_text(encoding="utf-8")
        heading = f"- **{name}**\n  - How to check it. "
        self.assertEqual(guide.partition(heading)[2].partition("\n")[0], rule)
        self.assertIn("a record already kept with the project", rule)
        for requirement in (
            "one file, use the SHA-256 of the final file",
            "a repository delivered as source, use the full commit",
            "a copied folder, use the SHA-256 of the retained list",
            "every other delivery, use the version and full source commit",
            "In the reason, record each target, its actual identity values, the record location and the finding.",
            "pass only when every intended target matches its passing record",
            "In every later round, retry this check and set its round to the current project round.",
        ):
            self.assertIn(requirement, rule)
        self.assertIn("ties that copy to a successful test run", rule)
        self.assertIn("supporting evidence only and cannot make this check pass", rule)
        self.assertIn("name the record the owner must supply in the reason", rule)

    def test_public_skill_branding_is_limited_to_the_approved_credit(self):
        credit = "Made with checkflow, a WorkSpace Labs skill"
        for path in SKILL.rglob("*"):
            if path.suffix in {".md", ".json", ".py", ".txt", ".css"} and path.is_file():
                text = path.read_text(encoding="utf-8").replace(credit, "")
                self.assertNotIn("workspace labs", text.casefold(), path.name)

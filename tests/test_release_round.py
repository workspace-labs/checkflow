"""Try the release identity check's round rule through the checkflow CLI."""

import json

from checkflow_case import CheckflowCase, RELEASE_IDENTITY
from clean_bakery import make_clean_bakery


class ReleaseRoundTests(CheckflowCase):
    def clean_round(self):
        """A Clean bakery in round 2, with every row tried in round 2."""
        make_clean_bakery(self.project)
        self.success("report")
        self.assertEqual(self.verdict(), "Clean")
        return self.read_current()

    def verdict(self):
        report = self.report.read_text(encoding="utf-8")
        return report.partition("## Verdict\n")[2].partition("\n## ")[0].strip()

    def release_line(self):
        report = self.report.read_text(encoding="utf-8")
        return next(line for line in report.splitlines() if RELEASE_IDENTITY in line and line.startswith("- **"))

    def set_release(self, content, **values):
        next(row for row in content["checks"] if row["check"] == RELEASE_IDENTITY).update(values)
        return content

    def test_release_evidence_from_an_earlier_round_blocks_clean(self):
        self.clean_round()
        self.success("next-round")
        self.success("report")
        verdict = self.verdict()
        self.assertTrue(verdict.startswith("Not clean"), verdict)
        self.assertIn(f"- The check '{RELEASE_IDENTITY}' is from round 2. Try it again in round 3.", verdict)
        self.assertEqual(len(verdict.splitlines()), 3, "The stale release check is the only gap.")
        self.assertIn(f"**pass** · {RELEASE_IDENTITY} · round 2. Reason:", self.release_line())

    def test_fresh_release_evidence_restores_clean_and_keeps_the_rest_of_the_history(self):
        before = self.clean_round()
        self.success("next-round")
        after = self.retry_release_check()
        self.success("report")
        self.assertEqual(self.verdict(), "Clean")
        self.assertIn(f"{RELEASE_IDENTITY} · round 3. Reason:", self.release_line())
        self.assertEqual(after["points"], before["points"])
        self.assertTrue(all(row["round"] == 2 for row in after["points"]))
        others = [row for row in after["checks"] if row["check"] != RELEASE_IDENTITY]
        self.assertEqual(others, [row for row in before["checks"] if row["check"] != RELEASE_IDENTITY])
        archived = json.loads((self.output / "check.round-2.json").read_text(encoding="utf-8"))
        self.assertEqual(archived, before)

    def test_only_the_release_identity_check_must_be_fresh(self):
        content = self.clean_round()
        self.success("next-round")
        content = self.retry_release_check()
        self.assertEqual({row["round"] for row in content["checks"] if row["check"] != RELEASE_IDENTITY}, {2})
        self.success("report")
        self.assertEqual(self.verdict(), "Clean")
        for line in self.report.read_text(encoding="utf-8").partition("## Project checks")[2].splitlines():
            if line.startswith("- **") and RELEASE_IDENTITY not in line:
                self.assertNotRegex(line, r"· round [0-9]+\.")

    def test_a_stale_release_check_blocks_clean_whatever_its_result(self):
        self.clean_round()
        self.success("next-round")
        for result in ("pass", "does not apply"):
            with self.subTest(result=result):
                self.write_current(self.set_release(self.read_current(), result=result,
                                                    reason="No fresh evidence was written in this round."))
                self.success("report")
                self.assertIn("is from round 2. Try it again in round 3.", self.verdict())

    def test_a_stale_release_check_adds_to_other_gaps(self):
        self.clean_round()
        self.success("next-round")
        content = self.set_release(self.read_current(), result="fail",
                                   reason="The candidate has no passing test record.")
        self.write_current(content)
        self.success("report")
        verdict = self.verdict()
        self.assertIn("1 failed project checks", verdict)
        self.assertIn("is from round 2. Try it again in round 3.", verdict)

    def test_first_round_needs_no_earlier_evidence(self):
        content = self.finished_answer()
        for point in content["points"]:
            point.update(mark="covered", gap="")
        for check in content["checks"]:
            check["result"] = "pass"
        content["changes"] = [dict(row, decision="keep", done=True) for row in content["changes"]]
        content["problems"] = [dict(row, state="fixed") for row in content["problems"]]
        content["points"] = [dict(row, mark="changed") if any(
            change.get("point") == row["id"] for change in content["changes"]) else row
            for row in content["points"]]
        self.write_current(content)
        self.success("report")
        self.assertEqual(self.verdict(), "Clean")
        self.assertIn(f"{RELEASE_IDENTITY} · round 1. Reason:", self.release_line())

    def test_the_client_document_waits_for_fresh_release_evidence(self):
        self.clean_round()
        self.success("next-round")
        self.refusal("document", "Not clean")

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from satd_analysis import (  # noqa: E402
    REMOVAL_COMMENT,
    REMOVAL_FILE,
    Tracker,
    classify,
    is_fix,
    kaplan_meier,
    logrank,
    parse_log,
    satd_text,
)


def commit(sha: str, when: str, message: str, diff: str) -> list[str]:
    return [f"\x01{sha} {when} {message}\x03\n", *[line + "\n" for line in diff.strip().splitlines()]]


class ClassificationTests(unittest.TestCase):
    def test_managed_debt_has_owner_or_issue(self) -> None:
        self.assertEqual(classify("// TODO(beorn7): faster"), "riadený")
        self.assertEqual(classify("// TODO(#1234): remove"), "riadený")
        self.assertEqual(classify("// TODO: see #8313"), "riadený")
        self.assertEqual(classify("// TODO(https://github.com/x/y/issues/17900): move"), "riadený")
        self.assertEqual(classify("// TODO: fix later"), "neriadený")
        self.assertEqual(classify("// FIXME handle errors"), "neriadený")

    def test_only_comment_markers_count(self) -> None:
        self.assertIsNone(satd_text('x := "TODO"'))
        self.assertIsNone(satd_text("// Todo list of things"))
        self.assertIsNone(satd_text("// TODOs are tracked elsewhere"))
        self.assertEqual(satd_text("\tfoo() //  TODO:   later"), "// TODO: later")

    def test_fix_commit_detection(self) -> None:
        self.assertTrue(is_fix("tsdb: fix race in head"))
        self.assertTrue(is_fix("Merge pull request #1 from a/b\n\nFixes crash"))
        self.assertFalse(is_fix("Add prefix option"))


class TrackerTests(unittest.TestCase):
    def run_log(self, lines: list[str]) -> Tracker:
        tracker = Tracker()
        for item in parse_log(lines):
            tracker.apply(item)
        return tracker

    def test_lifecycle_move_edit_and_removal(self) -> None:
        log = (
            commit("a1", "2020-01-01T00:00:00+00:00", "add", """
diff --git a/x.go b/x.go
new file mode 100644
--- /dev/null
+++ b/x.go
@@ -0,0 +1,3 @@
+package x
+// TODO: first
+// TODO(bob): second
""")
            + commit("b2", "2020-02-01T00:00:00+00:00", "move", """
diff --git a/x.go b/y.go
similarity index 90%
rename from x.go
rename to y.go
--- a/x.go
+++ b/y.go
@@ -2 +2 @@
-// TODO: first
+// TODO: first, reworded
""")
            + commit("c3", "2020-03-01T00:00:00+00:00", "fix bug", """
diff --git a/y.go b/y.go
--- a/y.go
+++ b/y.go
@@ -3 +2,0 @@
-// TODO(bob): second
""")
        )
        tracker = self.run_log(log)
        first, second = tracker.instances
        self.assertEqual(len(tracker.instances), 2)
        self.assertEqual((first.group, first.path, first.edited, first.removed), ("neriadený", "y.go", True, None))
        self.assertEqual((second.group, second.removal_kind), ("riadený", REMOVAL_COMMENT))
        self.assertEqual(tracker.lines["y.go"], 2)
        self.assertEqual(tracker.file_groups(), {"y.go": "neriadený"})

    def test_deleted_file_is_separate_removal_kind(self) -> None:
        log = (
            commit("a1", "2020-01-01T00:00:00+00:00", "add", """
diff --git a/x.go b/x.go
new file mode 100644
--- /dev/null
+++ b/x.go
@@ -0,0 +1 @@
+// HACK: tmp
""")
            + commit("b2", "2020-02-01T00:00:00+00:00", "drop", """
diff --git a/x.go b/x.go
deleted file mode 100644
--- a/x.go
+++ /dev/null
@@ -1 +0,0 @@
-// HACK: tmp
""")
        )
        tracker = self.run_log(log)
        self.assertEqual(tracker.instances[0].removal_kind, REMOVAL_FILE)
        self.assertNotIn("x.go", tracker.lines)


class SurvivalTests(unittest.TestCase):
    def test_kaplan_meier_with_censoring(self) -> None:
        curve = kaplan_meier([1, 2, 3, 4], [True, False, True, True])
        self.assertEqual(curve["survival"].round(4).tolist(), [1.0, 0.75, 0.375, 0.0])

    def test_logrank_identical_groups(self) -> None:
        chi2, p = logrank([1, 2, 3], [True, True, True], [1, 2, 3], [True, True, True])
        self.assertAlmostEqual(chi2, 0.0)
        self.assertAlmostEqual(p, 1.0)


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jabref_drift_analysis import (  # noqa: E402
    ENFORCEMENT_EVENTS,
    is_main_source,
    layer_of,
    layer_rule_enforced,
    target_of,
)


class LayerMappingTests(unittest.TestCase):
    def test_layer_of_both_package_roots(self) -> None:
        self.assertEqual(layer_of("org.jabref.logic.importer"), "logic")
        self.assertEqual(layer_of("net.sf.jabref.gui.maintable"), "gui")
        self.assertEqual(layer_of("org.jabref.model"), "model")
        self.assertIsNone(layer_of("com.google.common.base"))

    def test_framework_targets_and_exceptions(self) -> None:
        self.assertEqual(target_of("javax.swing.JButton"), "framework")
        self.assertEqual(target_of("javafx.scene.control.Button"), "framework")
        # Výnimky zhodné s architektonickými testami JabRef.
        self.assertIsNone(target_of("javafx.collections.ObservableList"))
        self.assertIsNone(target_of("javafx.beans.property.StringProperty"))
        self.assertIsNone(target_of("javafx.scene.paint.Color"))
        self.assertIsNone(target_of("java.awt.geom.Point2D"))

    def test_only_production_sources_are_measured(self) -> None:
        self.assertTrue(is_main_source("jablib/src/main/java/org/jabref/logic/A.java"))
        self.assertTrue(is_main_source("src/main/java/net/sf/jabref/gui/B.java"))
        self.assertFalse(is_main_source("src/test/java/org/jabref/logic/ATest.java"))
        self.assertFalse(is_main_source("src/main/resources/x.properties"))


class EnforcementTimelineTests(unittest.TestCase):
    def test_events_are_chronological(self) -> None:
        days = [event[0] for event in ENFORCEMENT_EVENTS]
        self.assertEqual(days, sorted(days))

    def test_enforcement_periods(self) -> None:
        self.assertFalse(layer_rule_enforced("2015-09-30"))
        self.assertTrue(layer_rule_enforced("2018-01-01"))
        self.assertFalse(layer_rule_enforced("2022-06-01"))
        self.assertTrue(layer_rule_enforced("2024-09-15"))
        self.assertTrue(layer_rule_enforced("2026-01-01"))


if __name__ == "__main__":
    unittest.main()

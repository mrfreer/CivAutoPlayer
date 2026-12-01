"""Automated architectural invariant checks enforcing CHARTER.md."""
from __future__ import annotations

import ast
from pathlib import Path
import unittest

from civ_strategy import civ1_rules

ROOT = Path(__file__).resolve().parent


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    return found


class ArchitectureBoundaryTests(unittest.TestCase):
    def test_pure_vision_packages_never_import_ram_readers(self):
        forbidden = {"gamestate", "terrain"}
        for pkg in ("civ_env", "civ_world", "civ_strategy"):
            files = sorted((ROOT / pkg).rglob("*.py"))
            self.assertTrue(files, f"Expected Python files under {pkg}/")
            for path in files:
                imports = _imported_modules(path)
                self.assertFalse(
                    imports & forbidden,
                    f"{path.relative_to(ROOT)} violates CHARTER.md pure-vision boundary: {imports & forbidden}",
                )
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("ReadProcessMemory", text, str(path))

    def test_civ_strategy_is_pure_python_without_ui_dependencies(self):
        forbidden = {"winio", "ocr", "PIL", "ctypes", "civbot", "gamestate", "terrain"}
        for path in sorted((ROOT / "civ_strategy").rglob("*.py")):
            imports = _imported_modules(path)
            self.assertFalse(
                imports & forbidden,
                f"{path.relative_to(ROOT)} must remain pure Python: {imports & forbidden}",
            )

    def test_civ1_rules_contain_zero_civ2_hallucinations(self):
        civ2_items = {
            "Harbour", "Sewer System", "Stock Exchange", "Supermarket",
            "Research Lab", "King Richard's Crusade", "Marco Polo's Embassy",
            "Adam Smith's Trading Co.", "Coastal Fortress", "SAM Battery",
            "Solar Plant", "Super Highways", "Police Station", "Port Facility",
        }
        all_names = (
            set(civ1_rules.CIV1_BUILDINGS)
            | set(civ1_rules.CIV1_WONDERS)
            | set(civ1_rules.CIV1_SPACESHIP_PARTS)
            | set(civ1_rules.SCIENCE_TECH_ORDER)
        )
        self.assertFalse(all_names & civ2_items, f"Civ II items leaked: {all_names & civ2_items}")
        self.assertIn("Barracks", civ1_rules.CIV1_BUILDINGS)
        self.assertIn("SETI Program", civ1_rules.CIV1_WONDERS)
        self.assertIn("Apollo Program", civ1_rules.CIV1_WONDERS)
        self.assertIn("Republic", civ1_rules.GOVERNMENT_ORDER_SCIENCE)
        self.assertIn("Democracy", civ1_rules.GOVERNMENT_ORDER_SCIENCE)
        self.assertEqual(civ1_rules.COMBAT_MULTIPLIERS["city_walls"], 3.0)


if __name__ == "__main__":
    unittest.main()

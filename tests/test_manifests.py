import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestAgentManifests(unittest.TestCase):
    def test_all_json_manifests_valid(self):
        manifests = [
            REPO_ROOT / "plugin.json",
            REPO_ROOT / ".claude-plugin" / "plugin.json",
            REPO_ROOT / ".claude-plugin" / "marketplace.json",
            REPO_ROOT / ".antigravity-plugin" / "plugin.json",
            REPO_ROOT / ".agents" / "plugins" / "marketplace.json",
            REPO_ROOT / "gemini-extension.json",
        ]
        for path in manifests:
            self.assertTrue(path.exists(), f"Missing manifest: {path}")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)
            self.assertIn("name", data)
            if "license" in data:
                self.assertEqual(data["license"], "Apache-2.0", f"{path} should use Apache-2.0")

    def test_skills_conform_to_agent_skills_standard(self):
        skills_dir = REPO_ROOT / "skills"
        for expected in ("md-to-epub", "send-to-kindle"):
            skill_dir = skills_dir / expected
            skill_md = skill_dir / "SKILL.md"
            self.assertTrue(skill_md.exists(), f"Missing {skill_md}")
            text = skill_md.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"{skill_md} missing YAML frontmatter")
            m_name = re.search(r"^name:\s*([a-z0-9-]+)\s*$", text, re.M)
            self.assertIsNotNone(m_name, f"{skill_md} missing valid name")
            self.assertEqual(m_name.group(1), expected)
            self.assertIn("description:", text)
            self.assertIn("license: Apache-2.0", text)
            self.assertTrue((skill_dir / "agents" / "openai.yaml").exists())

    def test_repo_hygiene_and_logo_svg(self):
        self.assertTrue((REPO_ROOT / "AGENTS.md").exists())
        self.assertTrue((REPO_ROOT / ".gitignore").exists())
        self.assertIn("Apache License", (REPO_ROOT / "LICENSE").read_text(encoding="utf-8"))
        logo = REPO_ROOT / "assets" / "logo.svg"
        self.assertTrue(logo.exists())
        ET.fromstring(logo.read_bytes())


if __name__ == "__main__":
    unittest.main()

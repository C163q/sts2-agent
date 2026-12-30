import json
import unittest

from scripts._bootstrap import ROOT
from sts2_mcp.mcp_server import SERVER_VERSION


class ReadmeVersionTests(unittest.TestCase):
    def test_component_versions_match_readme(self):
        manifest = json.loads((ROOT / "src/Sts2Agent/Sts2Agent.json").read_text(encoding="utf-8"))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        rows = [line.split("|") for line in readme.splitlines() if line.startswith("|")]
        versions = {row[1].strip(): row[2].strip() for row in rows if len(row) >= 4}
        for component, version in (("本项目 Mod", manifest["version"]), ("MCP 服务", SERVER_VERSION)):
            with self.subTest(component=component):
                self.assertIn(f"`{version}`", versions[component])

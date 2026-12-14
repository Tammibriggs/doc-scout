"""The skill in skills/ (docs/PLAN.md section 22): its frontmatter keeps to the Agent Skills fields
the README promises, and the link the API gives agents points at a skill that exists."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).parent.parent
SKILLS = sorted((ROOT / "skills").glob("*/SKILL.md"))


def test_each_skill_keeps_to_the_frontmatter_other_tools_accept():
    assert SKILLS
    for path in SKILLS:
        text = path.read_text(encoding="utf-8")
        assert text.startswith("---\n"), path
        meta = yaml.safe_load(text.split("---", 2)[1])
        assert set(meta) <= {"name", "description", "license", "compatibility"}, path
        assert meta["name"] == path.parent.name and len(meta["name"]) <= 64, path
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", meta["name"]), path
        assert 0 < len(meta["description"]) <= 1024 and len(meta.get("compatibility", "")) <= 500, path


def test_the_api_links_agents_to_a_skill_that_exists():
    # Read as text, so this runs without the hosted extras (a folder renamed on 14 Dec 2026).
    web = (ROOT / "docscout" / "hosted" / "web.py").read_text(encoding="utf-8")
    links = re.findall(r"github\.com/Tammibriggs/doc-scout/tree/main/(skills/[\w-]+)", web)
    assert links and all((ROOT / link / "SKILL.md").is_file() for link in links)

import json
import subprocess
import sys

from evidport_workbench.app import ROOT
from evidport_workbench.audit import evaluate
from evidport_workbench.models import MODES, AuditRequest


def test_export_all_interactions_is_portable_and_reproducible(tmp_path):
    dest = tmp_path / "nested/bundle.json"
    subprocess.run(
        [sys.executable, "scripts/export_static_demo.py", "--output", str(dest)], cwd=ROOT, check=True
    )
    assert dest.read_bytes() == (ROOT / "frontend/public/demo-bundle.json").read_bytes()
    bundle = json.loads(dest.read_text())
    assert bundle["schema_version"] == 1 and len(bundle["cases"]) == 3
    assert str(ROOT) not in json.dumps(bundle["mcp"])
    assert len(bundle["cards"]) == 48
    for case in bundle["cases"]:
        for preset in case["presets"]:
            for mode in MODES:
                for semantic in (True, False):
                    key = f"{case['id']}/{preset['id']}/{mode}/{str(semantic).lower()}"
                    card = bundle["cards"][key]
                    assert card["quote"] == preset["quote"] and card["admission"]["mode"] == mode
                    assert (card["semantic"]["label"] == "disabled") != semantic
        p = case["presets"][0]
        request = AuditRequest(
            document=case["document"],
            profile=case["profile"],
            **{k: v for k, v in p.items() if k not in {"id", "label"}},
        )
        assert (
            evaluate(request).model_dump(mode="json")
            == bundle["cards"][f"{case['id']}/{p['id']}/hybrid_hazard_first/true"]
        )

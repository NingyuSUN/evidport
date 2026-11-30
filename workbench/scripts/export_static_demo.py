#!/usr/bin/env python3
"""Materialize every supported demo interaction through the same live audit function."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/src"))

from evidport_workbench.audit import evaluate, health  # noqa: E402
from evidport_workbench.cases import demo_cases  # noqa: E402
from evidport_workbench.mcp_config import configurations  # noqa: E402
from evidport_workbench.models import MODES, AuditRequest  # noqa: E402


def export(path: Path) -> int:
    cases = demo_cases()
    cards = {}
    for case in cases:
        for preset in case.presets:
            for mode in MODES:
                for semantic in (True, False):
                    req = AuditRequest(
                        document=case.document,
                        profile=case.profile,
                        admission_mode=mode,
                        enable_semantic_support=semantic,
                        **preset.model_dump(exclude={"id", "label"}),
                    )
                    key = "/".join((case.id, preset.id, mode, str(semantic).lower()))
                    cards[key] = evaluate(req).model_dump(mode="json")
    checkout = Path("/absolute/path/to/evidport")
    bundle = {
        "schema_version": 1,
        "health": health().model_dump(),
        "cases": [c.model_dump() for c in cases],
        "mcp": configurations(checkout / ROOT.name, str(checkout / ".venv/bin/python")).model_dump(),
        "cards": cards,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(bundle, handle, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        handle.write("\n")
    Path(handle.name).replace(path)
    path.chmod(0o644)
    return len(cards)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "frontend/public/demo-bundle.json")
    target = parser.parse_args().output
    print(f"Exported {export(target)} audit cards to {target}")

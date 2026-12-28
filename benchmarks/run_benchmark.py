"""Run SpecGate on 5 real / realistic specifications and save JSON + Markdown summary."""

import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from specgate import analyze_text

SPECS_DIR = ROOT / "benchmarks" / "specs"
SPECS_DIR.mkdir(parents=True, exist_ok=True)

# Copy our real previous HW artifact and our new SpecGate TZ into the benchmark suite
prev_tz = Path(r"C:\Users\Abylai\.gemini\antigravity\scratch\smart-bundles-spec-lab\docs\TZ_GOST34_v1.1.md")
if prev_tz.exists():
    shutil.copy2(prev_tz, SPECS_DIR / "04_smart_bundles_tz.md")
shutil.copy2(ROOT / "docs" / "TZ_GOST34_2020_v1.1.md", SPECS_DIR / "05_specgate_tz_v1.1.md")

results = []
for p in sorted(SPECS_DIR.glob("*.md")):
    text = p.read_text(encoding="utf-8")
    r = analyze_text(text, title=p.name)
    results.append({
        "file": p.name,
        "score": r.total_score,
        "grade": r.grade,
        "words": r.word_count,
        "gost_found": len(r.gost_found),
        "vague_count": len(r.vague_hits),
        "vague_hits": r.vague_hits[:6],
        "metric_count": len(r.metric_hits),
        "metric_hits": r.metric_hits[:6],
        "gost_missing": r.gost_missing,
        "findings": [
            {"id": f.rule_id, "title": f.title, "status": f.status, "score": f.score, "max": f.max_score, "detail": f.detail}
            for f in r.findings
        ],
    })
    print(f"{p.name:30s} | Score: {r.total_score:3d}/100 ({r.grade:12s}) | GOST: {len(r.gost_found)}/9 | Vague: {len(r.vague_hits):2d} | Metrics: {len(r.metric_hits):2d}")

out_json = ROOT / "benchmarks" / "results.json"
out_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSaved benchmark results -> {out_json}")

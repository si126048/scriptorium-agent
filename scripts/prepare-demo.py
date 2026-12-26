"""Prepare offline case data from the pinned witnesses or an external C01 corpus."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.host import demo

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", type=Path, nargs="?")
    args = parser.parse_args()
    output = ROOT / "output" / "theses-demo.json"
    showcase = ROOT / "examples/theses-1845-1888-showcase"
    if args.corpus:
        demo.prepare(args.corpus, showcase, output)
    else:
        sources = json.loads((showcase / "witnesses.json").read_text(encoding="utf-8"))
        demo.assemble(sources, showcase, output)
    print(output)

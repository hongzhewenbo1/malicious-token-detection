"""Scan one contract, or regenerate the report tables."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .evaluate import load_model, write
from .features import reasons
from .model import name_baseline, rule_baseline


def main() -> None:
    parser = argparse.ArgumentParser(description="Malicious-token detector")
    sub = parser.add_subparsers(dest="cmd", required=True)
    scan = sub.add_parser("scan", help="classify a Solidity file")
    scan.add_argument("path", type=Path)
    sub.add_parser("evaluate", help="train, test, and write report/generated")
    args = parser.parse_args()
    if args.cmd == "evaluate":
        write()
        print("wrote report/generated/")
        return
    source = args.path.read_text()
    model = load_model()
    probabilities = model.predict_proba(source)
    from .dataset import LABELS

    ranked = sorted(zip(LABELS, probabilities), key=lambda item: item[1], reverse=True)
    print(
        json.dumps(
            {
                "file": str(args.path),
                "name_baseline": name_baseline(source),
                "rules": rule_baseline(source),
                "logistic": ranked[0][0],
                "probabilities": {label: round(prob, 4) for label, prob in ranked},
                "justification": reasons(source),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

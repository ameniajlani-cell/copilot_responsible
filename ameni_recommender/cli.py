"""Dependency-free JSON command line interface for the recommender."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .engine import recommend


def _read_json(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ameni-recommend",
        description=(
            "Rank museum exhibits for one temporary visitor profile. "
            "No profile is stored and no route is computed."
        ),
    )
    parser.add_argument("--catalog", required=True, help="Path to a catalog JSON array")
    parser.add_argument("--profile", required=True, help="Path to a visitor profile JSON object")
    parser.add_argument("--options", help="Optional recommendation options JSON object")
    parser.add_argument(
        "--algorithm", choices=("v1_baseline", "v2_diversified"), help="Override algorithm"
    )
    parser.add_argument("--top-k", type=int, help="Override number of candidates")
    parser.add_argument(
        "--only-historical",
        action="store_true",
        default=None,
        help="Strictly filter out fictional_future items",
    )
    parser.add_argument("--min-relevance", type=float, help="Override relevance threshold")
    parser.add_argument("--mmr-lambda", type=float, help="Override MMR relevance weight")
    parser.add_argument("--output", help="Optional output JSON path (default: stdout)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        catalog = _read_json(args.catalog)
        profile = _read_json(args.profile)
        options = _read_json(args.options) if args.options else {}
        if not isinstance(options, dict):
            raise ValueError("options JSON must contain an object")
        overrides = {
            "algorithm": args.algorithm,
            "top_k": args.top_k,
            "only_historical": args.only_historical,
            "min_relevance": args.min_relevance,
            "mmr_lambda": args.mmr_lambda,
        }
        options.update(
            {name: value for name, value in overrides.items() if value is not None}
        )
        result = recommend(profile, catalog, options)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            Path(args.output).write_text(rendered, encoding="utf-8")
            print(f"Wrote recommendations to {args.output}", file=sys.stderr)
        else:
            print(rendered, end="")
    except (OSError, ValueError, TypeError) as error:
        parser.exit(2, f"ameni-recommend: error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

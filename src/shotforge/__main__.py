"""CLI: python -m shotforge {check|compile|models} [shot.json] [--json]"""
from __future__ import annotations

import argparse
import json
import sys

from .core import (MODEL_PROFILES, check_scene, check_shot, compile_prompt,
                   compile_scene, is_scene, load_shot)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="shotforge",
                                description="Compile and preflight-check AI video prompts before you spend quota.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("check", "compile"):
        sp = sub.add_parser(name)
        sp.add_argument("shot", help="path to a shot brief JSON file")
        sp.add_argument("--json", action="store_true", help="machine-readable output")
        sp.add_argument("--lang", choices=["en", "zh"], default="en",
                        help="compiled prompt label language (compile only)")
        sp.add_argument("--min-score", type=int, default=80,
                        help="check exits non-zero below this score (default 80)")
    sub.add_parser("models", help="list built-in model profiles")
    args = p.parse_args(argv)

    if args.cmd == "models":
        for key, prof in MODEL_PROFILES.items():
            print(f"{key:10s} {prof['label']}  (soft budget {prof['soft_char_budget']} chars)")
            print(f"{'':10s} {prof['style']}")
        return 0

    shot = load_shot(args.shot)
    if args.cmd == "compile":
        prompt = compile_scene(shot, lang=args.lang) if is_scene(shot) else compile_prompt(shot, lang=args.lang)
        print(json.dumps({"prompt": prompt, "chars": len(prompt)}, ensure_ascii=False, indent=2)
              if args.json else prompt)
        return 0

    report = check_scene(shot) if is_scene(shot) else check_shot(shot)
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"Score: {report.score}/100  -  {report.verdict}")
        for f in report.findings:
            mark = {"error": "✗", "warn": "!", "tip": "·"}[f.severity]
            print(f"  {mark} [{f.code}] {f.message} (-{f.deduction})")
        if not report.findings:
            print("  No findings. Probe one generation, then judge motion with your own eyes.")
    return 0 if report.score >= args.min_score and not any(
        f.severity == "error" for f in report.findings) else 1


if __name__ == "__main__":
    sys.exit(main())

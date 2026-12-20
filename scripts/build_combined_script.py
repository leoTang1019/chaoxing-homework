#!/usr/bin/env python3
"""Build one page-context script that fills answers and immediately verifies them."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .build_fill_script import build_script as build_fill_script
    from .build_verify_script import build_script as build_verify_script
except ImportError:
    from build_fill_script import build_script as build_fill_script
    from build_verify_script import build_script as build_verify_script


def build_script(answers: dict) -> str:
    fill_script = build_fill_script(answers)
    verify_script = build_verify_script(answers)
    return (
        "(()=>{"
        f"const fill=JSON.parse({fill_script});"
        f"const verify=JSON.parse({verify_script});"
        "const out=JSON.stringify({fill,verify});"
        "if(typeof copy==='function')copy(out);return out;"
        "})()"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers_json", type=Path)
    parser.add_argument("output_js", type=Path)
    args = parser.parse_args()

    data = json.loads(args.answers_json.read_text(encoding="utf-8-sig"))
    script = build_script(data)
    args.output_js.write_text(script, encoding="utf-8")
    print(f"Wrote {args.output_js} ({len(script)} chars)")


if __name__ == "__main__":
    main()

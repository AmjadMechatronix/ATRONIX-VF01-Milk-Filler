#!/usr/bin/env python3
"""يولّد PDF من وثائق المنتج Markdown عبر Pandoc.

    python tools/docs_build.py            كل المستندات
    python tools/docs_build.py FC PC      نوعين بعينهما

يفحص رموز الأعطال أولاً، فلا يخرج PDF لا يطابق الكود.
يحتاج Pandoc و XeLaTeX، وخطًا عربيًا مثبّتًا (IBM Plex Sans Arabic).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "product"
OUT = ROOT / "docs" / "release"
FONT = "IBM Plex Sans Arabic"


def build(md):
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = OUT / (md.stem + ".pdf")
    cmd = [
        "pandoc", str(md), "-o", str(pdf),
        "--pdf-engine=xelatex",
        "-V", f"mainfont={FONT}",
        "-V", "dir=rtl",
        "-V", "lang=ar",
        "-V", "geometry:a4paper",
        "-V", "geometry:top=20mm,bottom=22mm,inner=22mm,outer=16mm",
        "--toc", "--toc-depth=2",
    ]
    print("  ->", pdf.name)
    subprocess.run(cmd, check=True)


def main(argv):
    check = ROOT / "tools" / "check_fault_codes.py"
    if check.exists():
        r = subprocess.run([sys.executable, str(check)])
        if r.returncode:
            print("\nتوقف: الوثيقة لا تطابق الكود. أصلح أولاً.")
            return r.returncode

    docs = sorted(SRC.glob("ATX-*.md"))
    if argv:
        want = {a.upper() for a in argv}
        docs = [d for d in docs if any(f"-{w}-" in d.name.upper() for w in want)]
    if not docs:
        print("لا مستند مطابق.")
        return 1

    print(f"توليد {len(docs)} مستندًا:")
    for d in docs:
        build(d)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

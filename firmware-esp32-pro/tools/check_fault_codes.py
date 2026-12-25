#!/usr/bin/env python3
"""يفشل إن اختلف جدول رموز الأعطال في الوثيقة عن الكود.

المصدر الوحيد للرموز هو ``firmware/fault_codes.py``. والوثيقة
``docs/product/ATX-VF01-FC-001_FaultCodes_AR.md`` يجب أن تحمل كل رمز فيه
ولا تحمل رمزًا ليس فيه. يُشغَّل في CI وقبل كل Rev.

    python tools/check_fault_codes.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "firmware" / "fault_codes.py"
DOC = ROOT / "docs" / "product" / "ATX-VF01-FC-001_FaultCodes_AR.md"

PATTERN = re.compile(r"\b([EW]-\d{2})\b")


def codes_in_code(text):
    """الرموز المعرَّفة كمفاتيح في قاموس TEXT.

    مفتاح القاموس وحده يُحتسب (``"E-25":``)، فلا يدخل رمز ورد في تعليق
    أو في مثال داخل docstring."""
    return {m.group(1) for m in re.finditer(r'"([EW]-\d{2})"\s*:', text)}


def codes_in_doc(text):
    return {m.group(1) for m in PATTERN.finditer(text)}


ROW = re.compile(r"^\| `([EW]-\d{2})` \| ([^|]+?) \|", re.M)


def texts_in_doc(text):
    """النص المعروض كما كتبه عمود الجدول، لكل رمز له سطر."""
    return dict(ROW.findall(text))


def texts_in_code(text):
    return dict(re.findall(r'"([EW]-\d{2})":\s*"([^"]*)"', text))


def main():
    missing_file = [p for p in (CODE, DOC) if not p.exists()]
    if missing_file:
        for p in missing_file:
            print(f"ناقص: {p.relative_to(ROOT)}")
        return 1

    in_code = codes_in_code(CODE.read_text(encoding="utf-8"))
    in_doc = codes_in_doc(DOC.read_text(encoding="utf-8"))

    only_code = sorted(in_code - in_doc)
    only_doc = sorted(in_doc - in_code)

    # الرمز وحده لا يكفي: نص الوثيقة يجب أن يطابق نص الكود حرفًا بحرف،
    # وإلا قرأ المشغّل رسالة وقرأ الدعم غيرها. الرموز ذات المعامل (E-21)
    # تُلحق حالة الجهاز بين قوسين في الوثيقة، فيكفي أن تبدأ بنص الكود.
    doc_txt = texts_in_doc(DOC.read_text(encoding="utf-8"))
    code_txt = texts_in_code(CODE.read_text(encoding="utf-8"))
    differs = sorted(c for c in set(doc_txt) & set(code_txt)
                     if not doc_txt[c].startswith(code_txt[c]))

    if not only_code and not only_doc and not differs:
        print(f"متطابق: {len(in_code)} رمزًا في الكود والوثيقة.")
        return 0

    for c in differs:
        print(f"نص مختلف {c}: الكود {code_txt[c]!r} والوثيقة {doc_txt[c]!r}")

    if only_code:
        print("في الكود ولا سطر له في الوثيقة:")
        for c in only_code:
            print(f"  {c}")
    if only_doc:
        print("في الوثيقة ولا مقابل له في الكود:")
        for c in only_doc:
            print(f"  {c}")
    print("\nأضف الناقص في نفس الـ commit وارفع Rev. الوثيقة.")
    return 1


if __name__ == "__main__":
    sys.exit(main())

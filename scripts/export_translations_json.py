"""Export translations.py's dicts to JSON for the Next.js frontend.

translations.py is the single source of truth for frontend/'s i18n — this
script keeps it that way instead of hand-porting ~350 entries (UI_STRINGS +
CATEGORY_ES) into TypeScript by hand,
which would drift the first time someone edited one side and not the other.

Output is a direct, unrestructured dump of each dict — same shape as the
Python source — so frontend/src/lib/i18n/useT.ts's lookup logic mirrors
translations.py's (former) t()/translate_category()/translate_account()
exactly.

Manual, committed output — not a Vercel build step. Run this by hand (and
commit the result) whenever translations.py changes:

    source .venv/bin/activate
    python scripts/export_translations_json.py

As of Phase 5 (2026-08-06), translations.py is pure data — no Streamlit
dependency, no functions, just UI_STRINGS/CATEGORY_ES. This
script's only remaining consumers are itself and scripts/seed_categories.py.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from translations import CATEGORY_ES, UI_STRINGS  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "frontend" / "src" / "lib" / "i18n" / "generated"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Account translations moved to the database (accounts.name_en): drop the
    # old generated file so it can't go stale with someone's account names.
    (OUT_DIR / "account_en.json").unlink(missing_ok=True)
    exports = {
        "ui_strings.json": UI_STRINGS,
        "category_es.json": CATEGORY_ES,
    }
    for filename, data in exports.items():
        path = OUT_DIR / filename
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {len(data)} entries to {path.relative_to(Path(__file__).resolve().parent.parent)}")


if __name__ == "__main__":
    main()

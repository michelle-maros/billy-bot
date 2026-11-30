# `onboarding/`

Where **your own copy** of the Excel onboarding template goes once you start
filling it in with real transaction history. The template itself
(`templates/budget-template.xlsx`, generic categories only, no personal
data) is tracked in the repo root, **not here** — copy it here first:

```bash
cp templates/budget-template.xlsx private/user/onboarding/budget-template.xlsx
```

Then open your copy, read the **Instrucciones** sheet, fill in **Cuentas** /
**Transacciones** / **Transferencias**, delete the example rows (highlighted),
and import it:

```bash
source .venv/bin/activate
python scripts/import_excel_template.py --dry-run   # validates, writes nothing
python scripts/import_excel_template.py --commit    # writes for real
```

`--commit` refuses to run if the database already has transactions (would
double-import everything — there's no dedup key), unless you also pass
`--force`.

The `.xlsx` here is **gitignored** (once filled in, it holds your real
transaction history) — this README is the only tracked file in this folder.
The blank template in `templates/` is safe to have in git because it's built
from static code (`scripts/seed_categories.py`'s `TAXONOMY`), never from a
live database — see `scripts/generate_excel_template.py`'s docstring for why
that distinction matters (an earlier version of this read categories off a
live connection and leaked the owner's own categories into
what was supposed to be a generic template).

This is how you load your own history.

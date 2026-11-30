"""PDF report of shared / couple expenses and who owes whom.

Generic: names, the partner's virtual ledger accounts and the settlement history
all come from the database (loaded once by scripts/seed_household.py from
private/user/household.yaml), so this works for anyone who tracks shared
expenses — see "Shared expenses" in README.md.

One currency per report, never summed across: the balance of the other
currencies is listed separately at the bottom. The balance comes from
`household_balance()` (it only counts expenses since the last settlement) and the
report asserts its own totals against it before writing the PDF.

Usage:
    .venv/bin/python scripts/couple_expenses_report.py                  # to today, base currency
    .venv/bin/python scripts/couple_expenses_report.py --date 2026-11-02
    .venv/bin/python scripts/couple_expenses_report.py --currency COP
    .venv/bin/python scripts/couple_expenses_report.py --since 2026-10-01   # whole month, marking
                                                                            # what was already settled
    .venv/bin/python scripts/couple_expenses_report.py --lang en --rate USD=0.8726

After paying each other, record it so the next report starts fresh:
    .venv/bin/python scripts/couple_expenses_report.py --record-settlement --amount 41.53 \
        --currencies EUR,USD            # advances the balance past --date for those currencies

Output defaults to private/user/outputs/reports/gastos-pareja-<date>.pdf
(gitignored — it contains real amounts).
"""
import argparse
import collections
import html
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from db.db import get_connection
from db.queries import (
    LABEL_SHARED_COUPLE,
    LABEL_SHARED_COUPLE_SETTLED,
    household_balance,
    household_ledger_accounts,
    household_member_names,
    household_setting,
    household_tracking_start,
    partner_ledger_account_names,
    record_household_settlement,
)

SYMBOLS = {"EUR": "€", "USD": "US$", "COP": "COP"}

T = {
    "es": {
        "title": "Gastos compartidos en pareja",
        "subtitle": "Resumen y análisis ({cur}, {a} a {b})",
        "intro": "Cubre los gastos compartidos en {cur} pendientes de dividir desde la última liquidación ({a}). "
                 "Cada moneda va por separado: no se suman monedas distintas.",
        "intro_all": "Cubre los gastos compartidos en {cur} desde {a}. Los anteriores a la última liquidación "
                     "({s}) ya están saldados y no entran al saldo.",
        "summary": "Resumen ({cur})",
        "total": "Total gastos compartidos", "paid_by": "Pagado por {n}", "fair": "Parte justa de cada uno (50%)",
        "square": "Cuentas claras: no hay saldo pendiente.",
        "owes": "{a} le debe {amt} a {b}.",
        "analysis": "Análisis",
        "covered": "{n} cubrió el {p:.0f}% del gasto compartido ({x} de {t}) y {m} el {q:.0f}% ({y}).",
        "biggest": "Las categorías más grandes: {items}.",
        "paid_mostly": "{n} pagó sobre todo: {items}.",
        "settled_n": "Hay {n} gasto(s) que ya se saldaron directamente entre los dos y NO entran al balance (ver abajo).",
        "bymonth": "Por mes", "month": "Mes", "total_h": "Total", "month_bal": "Saldo del mes",
        "owes_short": "{n} debe {amt}",
        "bycat": "Quién paga qué categoría", "cat": "Categoría", "by_h": "Pagado por {n}",
        "other": "Otras monedas (aparte, no se suman)",
        "other_none": "• {cur}: sin gastos compartidos pendientes.",
        "other_line": "• {cur}: total compartido {tot}. {a} le debe {amt} a {b}.",
        "other_conv": " Equivale a ~{c} a la tasa {r}.",
        "settled": "Ya saldados directamente (no entran al balance)",
        "before": "Gastos del periodo ya liquidados antes de {s} (no entran al saldo)",
        "detail": "Detalle de todos los gastos pendientes ({cur})",
        "date": "Fecha", "who": "Pagó", "amount": "Monto", "note": "Nota",
        "not_setup": "El seguimiento de gastos en pareja no está configurado: copia "
                     "private/user/household.example.yaml a household.yaml y corre scripts/seed_household.py.",
    },
    "en": {
        "title": "Shared couple expenses",
        "subtitle": "Summary and analysis ({cur}, {a} to {b})",
        "intro": "Covers shared expenses in {cur} still to be split since the last settlement ({a}). "
                 "Each currency is reported separately: different currencies are never added together.",
        "intro_all": "Covers shared expenses in {cur} since {a}. Anything before the last settlement "
                     "({s}) is already squared and not part of the balance.",
        "summary": "Summary ({cur})",
        "total": "Total shared expenses", "paid_by": "Paid by {n}", "fair": "Each one's fair share (50%)",
        "square": "All square: nothing outstanding.",
        "owes": "{a} owes {b} {amt}.",
        "analysis": "Analysis",
        "covered": "{n} covered {p:.0f}% of shared spending ({x} of {t}) and {m} {q:.0f}% ({y}).",
        "biggest": "Biggest categories: {items}.",
        "paid_mostly": "{n} mostly paid for: {items}.",
        "settled_n": "{n} expense(s) were already settled directly between you and are NOT in the balance (see below).",
        "bymonth": "By month", "month": "Month", "total_h": "Total", "month_bal": "Month balance",
        "owes_short": "{n} owes {amt}",
        "bycat": "Who pays for what", "cat": "Category", "by_h": "Paid by {n}",
        "other": "Other currencies (separate, not added)",
        "other_none": "• {cur}: no outstanding shared expenses.",
        "other_line": "• {cur}: shared total {tot}. {a} owes {b} {amt}.",
        "other_conv": " About {c} at rate {r}.",
        "settled": "Already settled directly (not in the balance)",
        "before": "Expenses in this period settled before {s} (not in the balance)",
        "detail": "All outstanding expenses ({cur})",
        "date": "Date", "who": "Paid", "amount": "Amount", "note": "Note",
        "not_setup": "Shared-expense tracking isn't set up: copy private/user/household.example.yaml "
                     "to household.yaml and run scripts/seed_household.py.",
    },
}


def fmt(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def money(x, cur):
    sym = SYMBOLS.get(cur, cur)
    return f"{fmt(x)} {sym}" if sym == "€" else f"{sym} {fmt(x)}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=date.today().isoformat(), help="cutoff YYYY-MM-DD (default today)")
    ap.add_argument("--since", help="show everything from this date (e.g. a whole month), marking what was already settled")
    ap.add_argument("--currency", help="report currency (default: household base_currency setting or the first ledger currency)")
    ap.add_argument("--lang", choices=sorted(T), help="es or en (default: household language setting, else es)")
    ap.add_argument("--rate", action="append", default=[], metavar="CUR=RATE",
                    help="optional conversion of another currency's balance into the report currency, e.g. USD=0.8726")
    ap.add_argument("--out", help="output PDF path")
    ap.add_argument("--record-settlement", action="store_true",
                    help="record that you settled up as of --date instead of generating a report")
    ap.add_argument("--amount", type=float, help="amount paid (with --record-settlement)")
    ap.add_argument("--currencies", help="comma list of currencies settled (default: the report currency)")
    args = ap.parse_args()
    today = args.date

    conn = get_connection()
    ledger = household_ledger_accounts(conn)
    if not ledger:
        sys.exit(T["es"]["not_setup"])
    cur = (args.currency or household_setting(conn, "base_currency") or sorted(ledger)[0]).upper()
    lang = args.lang or household_setting(conn, "language", "es")
    L = T.get(lang, T["es"])
    owner, partner = household_member_names(conn)

    if args.record_settlement:
        resume = (datetime.fromisoformat(today) + timedelta(days=1)).date().isoformat()
        currencies = [c.strip().upper() for c in (args.currencies or cur).split(",")]
        for c in currencies:
            b = household_balance(conn, c, date_to=today)
            payer = partner if b["owed_by_role"] == "partner" else owner
            sid = record_household_settlement(
                conn, c, resume, args.amount if c == cur else None, payer,
                partner if payer == owner else owner, None, None,
                f"balance at {today}: {b['owed_amount']:.2f} {c}")
            print(f"recorded settlement #{sid}: {c} resumes {resume}")
        return

    rates = {}
    for r in args.rate:
        k, v = r.split("=")
        rates[k.upper()] = float(v)

    tracking_start = household_tracking_start(conn, cur)
    since = args.since or tracking_start or "1900-01-01"
    bal = household_balance(conn, cur, date_to=today)
    partner_accounts = partner_ledger_account_names(conn)

    rows = conn.execute(
        """select substr(t.date,1,10) d, a.name acc, cat.name cat, t.amount, t.payee, t.note, t.labels
           from transactions t join accounts a on a.id=t.account_id join categories cat on cat.id=t.category_id
           where t.labels in (%s, %s) and t.type='expense' and a.currency=%s
             and t.date >= %s and t.date <= %s
           order by t.date, t.id""",
        (LABEL_SHARED_COUPLE, LABEL_SHARED_COUPLE_SETTLED, cur, since, today + "T23:59:59"),
    ).fetchall()
    # open = counts toward the balance, i.e. on/after the last settlement
    open_rows = [r for r in rows if r["labels"] == LABEL_SHARED_COUPLE and r["d"] >= tracking_start]
    before_rows = [r for r in rows if r["labels"] == LABEL_SHARED_COUPLE and r["d"] < tracking_start]
    settled = [r for r in rows if r["labels"] == LABEL_SHARED_COUPLE_SETTLED]

    who = lambda r: partner if r["acc"] in partner_accounts else owner
    by_cat = collections.defaultdict(lambda: {owner: 0.0, partner: 0.0})
    by_month = collections.defaultdict(lambda: {owner: 0.0, partner: 0.0})
    for r in open_rows:
        by_cat[r["cat"]][who(r)] += r["amount"]
        by_month[r["d"][:7]][who(r)] += r["amount"]

    # Sanity: the report's own totals must match household_balance exactly —
    # but only when the report covers the whole open period. With a --since
    # later than the last settlement it deliberately shows only part of it
    # (the summary still states the full balance), and this used to crash.
    if since <= (tracking_start or since):
        o_tot = sum(v[owner] for v in by_cat.values())
        p_tot = sum(v[partner] for v in by_cat.values())
        assert abs(o_tot - bal["owner_paid"]) < 0.01 and abs(p_tot - bal["partner_paid"]) < 0.01, (o_tot, p_tot, bal)
    owner_paid, partner_paid = bal["owner_paid"], bal["partner_paid"]

    styles = getSampleStyleSheet()
    H1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=20)
    H2 = ParagraphStyle("h2", parent=styles["Heading2"], spaceBefore=14)
    SUB = ParagraphStyle("sub", parent=styles["Heading3"], fontName="Helvetica-BoldOblique")
    BODY = ParagraphStyle("b", parent=styles["BodyText"], fontSize=9.5, leading=12.5)
    BIG = ParagraphStyle("big", parent=styles["Heading3"], fontSize=13, spaceBefore=10)
    CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10)
    HEAD_BG = colors.HexColor("#2f3e46")
    ZEBRA = colors.HexColor("#f1f1f1")

    def table(data, widths, right_cols=(), header=True):
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        st = [
            ("FONT", (0, 0), (-1, -1), "Helvetica", 8.5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for col in right_cols:
            st.append(("ALIGN", (col, 0), (col, -1), "RIGHT"))
        if header:
            st += [("BACKGROUND", (0, 0), (-1, 0), HEAD_BG), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
        for i in range(1 if header else 0, len(data)):
            if (i % 2 == 0) == header:
                st.append(("BACKGROUND", (0, i), (-1, i), ZEBRA))
        t.setStyle(TableStyle(st))
        return t

    def detail(rs):
        data = [[L["date"], L["who"], L["cat"], L["amount"], L["note"]]]
        for r in rs:
            note = " — ".join(x for x in (r["payee"], r["note"]) if x and x.strip())
            data.append([r["d"], who(r), html.unescape(r["cat"]), money(r["amount"], cur), Paragraph(html.escape(note), CELL)])
        return table(data, [0.85 * inch, 0.8 * inch, 1.7 * inch, 0.95 * inch, 2.7 * inch], right_cols=(3,))

    M = lambda x: money(x, cur)
    debtor = None if bal["owed_by_role"] is None else (partner if bal["owed_by_role"] == "partner" else owner)
    creditor = partner if debtor == owner else owner
    story = [
        Paragraph(L["title"], H1),
        Paragraph(L["subtitle"].format(cur=cur, a=since if since != "1900-01-01" else "—", b=today), SUB),
        Paragraph(
            (L["intro_all"].format(cur=cur, a=since, s=tracking_start) if args.since and tracking_start
             else L["intro"].format(cur=cur, a=tracking_start or "—")),
            BODY,
        ),
        Paragraph(L["summary"].format(cur=cur), H2),
        table(
            [
                [L["total"], M(bal["total"])],
                [L["paid_by"].format(n=owner), M(owner_paid)],
                [L["paid_by"].format(n=partner), M(partner_paid)],
                [L["fair"], M(bal["fair_share"])],
            ],
            [4.2 * inch, 2.0 * inch], right_cols=(1,), header=False,
        ),
        Paragraph(L["square"] if debtor is None else L["owes"].format(a=debtor, b=creditor, amt=M(bal["owed_amount"])), BIG),
    ]

    bullets = []
    if bal["total"] > 0:
        p = partner_paid / bal["total"] * 100
        bullets.append(L["covered"].format(n=partner, p=p, x=M(partner_paid), t=M(bal["total"]), m=owner, q=100 - p, y=M(owner_paid)))
    tops = sorted(by_cat.items(), key=lambda x: -(x[1][owner] + x[1][partner]))[:3]
    if tops:
        bullets.append(L["biggest"].format(items=", ".join(f"{k} ({M(v[owner] + v[partner])})" for k, v in tops)))
    for name in (owner, partner):
        top = [(k, v[name]) for k, v in sorted(by_cat.items(), key=lambda x: -x[1][name])[:2] if v[name] > 0]
        if top:
            bullets.append(L["paid_mostly"].format(n=name, items=", ".join(f"{k} ({M(v)})" for k, v in top)))
    if settled:
        bullets.append(L["settled_n"].format(n=len(settled)))
    story += [Paragraph(L["analysis"], H2)] + [Paragraph("• " + b, BODY) for b in bullets]

    story += [Paragraph(L["bymonth"], H2)]
    data = [[L["month"], L["total_h"], owner, partner, L["month_bal"]]]
    for m in sorted(by_month):
        v = by_month[m]
        net = v[owner] - (v[owner] + v[partner]) / 2
        saldo = L["owes_short"].format(n=(owner if net < 0 else partner), amt=M(abs(net)))
        data.append([m, M(v[owner] + v[partner]), M(v[owner]), M(v[partner]), saldo])
    story.append(table(data, [0.9 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 2.2 * inch], right_cols=(1, 2, 3, 4)))

    story += [Paragraph(L["bycat"], H2)]
    data = [[L["cat"], L["total_h"], L["by_h"].format(n=partner), L["by_h"].format(n=owner)]]
    for k, v in sorted(by_cat.items(), key=lambda x: -(x[1][owner] + x[1][partner])):
        data.append([k, M(v[owner] + v[partner]), M(v[partner]), M(v[owner])])
    story.append(table(data, [2.6 * inch, 1.2 * inch, 1.4 * inch, 1.4 * inch], right_cols=(1, 2, 3)))

    others = [c for c in sorted(ledger) if c != cur]
    shared_cur = {r["currency"] for r in conn.execute(
        "select distinct a.currency from transactions t join accounts a on a.id=t.account_id where t.labels=%s",
        (LABEL_SHARED_COUPLE,)).fetchall()}
    others = sorted(set(others) | (shared_cur - {cur}))
    if others:
        story += [Paragraph(L["other"], H2)]
        lines = []
        for oc in others:
            b = household_balance(conn, oc, date_to=today)
            if b["total"] == 0:
                lines.append(L["other_none"].format(cur=oc))
                continue
            d2 = partner if b["owed_by_role"] == "partner" else owner
            c2 = partner if d2 == owner else owner
            line = L["other_line"].format(cur=oc, tot=money(b["total"], oc), a=d2, b=c2, amt=money(b["owed_amount"], oc))
            if oc in rates:
                line += L["other_conv"].format(c=money(b["owed_amount"] * rates[oc], cur), r=rates[oc])
            lines.append(line)
        story.append(Paragraph("<br/>".join(lines), BODY))

    if settled:
        story += [Paragraph(L["settled"], H2), detail(settled)]
    if before_rows:
        story += [Paragraph(L["before"].format(s=tracking_start), H2), detail(before_rows)]
    story += [Paragraph(L["detail"].format(cur=cur), H2), detail(open_rows)]

    out = Path(args.out) if args.out else ROOT / "private/user/outputs/reports" / f"gastos-pareja-{today}.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(out), pagesize=letter, leftMargin=0.9 * inch, rightMargin=0.9 * inch,
        topMargin=0.8 * inch, bottomMargin=0.8 * inch, title=L["title"],
    ).build(story)
    print(out)
    print(cur, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in bal.items()})


if __name__ == "__main__":
    main()

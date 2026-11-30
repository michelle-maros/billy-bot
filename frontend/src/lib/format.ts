// Port of db/queries.py's fmt_amount/ZERO_DECIMAL_CURRENCIES — keep in sync
// if that set ever changes. COP formats with 0 decimals (nobody writes
// centavos), everything else with 2.
const ZERO_DECIMAL_CURRENCIES = new Set(["COP"]);

// The number alone, for places where the currency is already shown once
// (a group header) and repeating it would only force the figure to wrap.
export function fmtNumber(amount: number, currency: string): string {
  const decimals = ZERO_DECIMAL_CURRENCIES.has(currency) ? 0 : 2;
  return amount.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function fmtAmount(amount: number, currency: string): string {
  return `${fmtNumber(amount, currency)} ${currency}`;
}

// Today's date as YYYY-MM-DD in the device's own timezone — the default for
// every date input. `new Date().toISOString().slice(0, 10)` is the UTC date,
// which is already "tomorrow" every evening in UTC-5 time zones (from 19:00) and still
// "yesterday" for the first hour or two after midnight in Europe, so forms
// were pre-filling the wrong day.
export function todayLocalIso(): string {
  const d = new Date();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${month}-${day}`;
}

// A small icon per top-level category so a ledger row can be told apart at a
// glance. Keyed by the standard taxonomy (scripts/seed_categories.py); a
// category the table does not know (the owner's own, or a new one) gets a
// neutral dot instead of a wrong guess.
const ICONS: Record<string, string> = {
  "Food & Dining": "🍽️",
  "Dining out": "🍽️",
  "Transportation": "🚌",
  "Travel": "✈️",
  "Housing & Home": "🏠",
  "Health & Medical": "🩺",
  "Personal Care & Beauty": "💅",
  "Shopping": "🛍️",
  "Entertainment & Leisure": "🎉",
  "Sports & Fitness": "🏃",
  "Subscriptions & Software": "📱",
  "Education & Development": "🎓",
  "Gifts & Giving": "🎁",
  "Pets": "🐾",
  "Insurance": "🛡️",
  "Loans": "🏛️",
  "Savings & Investments": "📈",
  "Income": "💰",
  "Reimbursements & Settlements": "↩️",
  "Fees, Taxes & Professional Services": "🧾",
  "Work Expenses (Reimbursable)": "💼",
  "Miscellaneous": "•",
};

export function categoryIcon(group: string): string {
  return ICONS[group] ?? "•";
}

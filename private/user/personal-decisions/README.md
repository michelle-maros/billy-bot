# Personal decisions

This folder (under `private/user/`) holds memory specific to the user's
actual financial situation — real fee rates, specific merchant quirks,
reconciliation patterns tied to real accounts — as opposed to
code and documentation, which are safe to push.

**Never pushed to GitHub** — gitignored like the rest of `private/user/`,
except this README. Everything else in here can freely include real amounts,
rates, and personal context, since it never leaves this machine.

Structure: `INDEX.md` + one `NNN-slug.md` file per
entry (frontmatter: `title`, `date`; body: Fact, Why it matters, How to
apply).

# Codebase Map

_Last updated: (set this on the first real /update-map run)_

This file is the first stop before exploring any part of the codebase. Update it only via `/update-map` or `/where` — don't let it drift out of sync with what's actually true.

## Entry format

### `path/to/module`
- **Purpose**: what this module is for, one or two sentences.
- **Key exports**: the functions/classes/components other code actually imports from here.
- **Depended on by**: what breaks if this changes.
- **Gotchas**: anything non-obvious — ordering requirements, side effects, things that look like bugs but aren't.

---

*(Entries get added here via `/update-map` and `/where` as the codebase gets explored. Empty on first use — that's expected.)*

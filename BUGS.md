# Aletheia — Bug and Error Log

> Living document. Update this file whenever a bug is found or fixed.
> Before starting any debugging session, read this file first.
> Prevents re-investigating the same root cause twice.

---

## How to Add an Entry

Copy this template and fill it in:

```
### [MODULE] Short description of the bug
**Date:** YYYY-MM-DD
**Status:** Open | Fixed | Won't Fix
**Symptom:** What the observable failure looked like
**Root cause:** Why it actually happened
**Fix applied:** What was changed and where
**Files changed:** List of files modified
**Regression risk:** What could break again if this area is touched
```

---

## Active Bugs

*None yet — add entries here as bugs are found.*

---

## Fixed Bugs

*None yet — move entries here when fixed.*

---

## Recurring Patterns

> Update this section when you notice the same class of bug appearing more than once.

*None yet.*

---

## Notes for Agent

- Read this file at the start of any debugging session before touching code
- When you fix a bug, move its entry from Active to Fixed and fill in the fix
- When you encounter an error that takes more than 10 minutes to diagnose, add an entry
- If a fix touches a file listed in another entry's Regression Risk, re-test that bug
- Do not delete entries — mark them Won't Fix if not addressing

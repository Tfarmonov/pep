---
type: session
date: 2026-12-18
title: "2026-12-18 (Vercel crash fix)"
summary: "- First Vercel deploy failed at runtime (FUNCTION_INVOCATION_FAILED): create_app created instance/ inside the read-only code directory. Removed that line (the folder was unused); reproduced the crash"
generated: true
cssclasses: [pep-note, pep-session]
---

# 2026-12-18 (Vercel crash fix)

- First Vercel deploy failed at runtime (FUNCTION_INVOCATION_FAILED): `create_app` created `instance/` inside the read-only code directory. Removed that line (the folder was unused); reproduced the crash and the fix on a read-only copy as a non-root user.

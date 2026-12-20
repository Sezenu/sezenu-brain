---
name: brain-receipt
description: Record a completed result and next action with verifiable project sources.
---

# Receipt

After meaningful work, identify what actually changed, checks performed and anything unresolved. If no durable result exists, skip. Respect no-memory requests. Read the supporting project note before citing it. If the only evidence is outside the vault, first ask to save a short private summary with brain-save. Do not copy repository contents.

Set --agent to the actual submitting client (Claude Code, Codex, Human or Other). This is an attribution label, not verification. Run python brain.py receipt --project "PROJECT" --done "RESULT" --next "NEXT" --ref "Projects/PROJECT/Decision.md". Repeat --ref for additional sources. Read back the new handoff with brain-recall. Do not report automatic verification or write duplicate receipts.

Run from the installed workspace. Substitute literal arguments without shell interpolation. Never store secrets. Respect [no-memory].

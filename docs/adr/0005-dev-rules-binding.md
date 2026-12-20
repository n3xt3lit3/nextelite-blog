# 0005. Dev rules are binding

Status: accepted (Nemine, 2026-12-01)

## Decision

From 2026-12-01 the NextElite dev rules are binding:

- Briefs are outcome-first.
- Every pull request has a preview and a short checklist: build, what the user sees, intended change.
- Few tests, mostly integration and smoke checks near the user.
- A different model reviews medium or larger changes. The same model never approves its own work.
- Humans keep UI, product, pricing, and spend decisions.

## Why it isn't obvious

The full rule file lives in the NextElite workspace, not in this repo.

## Conditions

This governs the Dev bot's pull request workflow. It does not replace the review chain in AGENTS.md.

## Source

Nemine card yes, 2026-12-01 15:13 Europe/Oslo ("Yes, make the Vercel dev rules binding for Dev"); full rule file lives in the NextElite workspace, not in this repo.

# Code-Reuse Thinking Guide

> Thinking checklist for reusing and DRY-ing code. Points to specs — does not duplicate them.

---

## When to Use

Use this checklist when adding a second occurrence of logic you've already written, or when deciding whether to extract shared code.

## Checklist

1. **Is it the same contract?**
   - [ ] Same backend response shape / same entity → share the API module function (`api/index.ts`)
   - [ ] Same entity rendered in two views (server in role page + server page) → share a `ServerOut` type, NOT a component yet
   - [ ] Same permission logic → always reuse `hasPermission` / `v-permission` (never re-implement)

2. **Backend reuse**
   - [ ] Same serialization helper (`_server_out`) used by list + detail + create/update responses — keep it module-level in the api file
   - [ ] Auth checks: use `get_current_user` / `require_permission` / `has_resource` from `core/deps.py` — never inline token parsing
   - [ ] Credential encrypt/decrypt: `encrypt_credential()` / `decrypt_credential()` in `core/security.py` — single place
   - [ ] DB session: `Depends(get_db)` everywhere; WebSocket uses `SessionLocal()` directly (only exception)

3. **Frontend reuse**
   - [ ] Second `el-dialog` form with identical shape → extract a shared component in `src/components/`
   - [ ] Second identical `load()` + `loading` + table pattern → extract `useList` composable (see hook-guidelines.md)
   - [ ] Provider/tag maps (`providerName`/`providerTag`) duplicated → move to `utils/` plain functions
   - [ ] Repeated `ElMessage.success('保存成功'); dialogVisible=false; load()` → keep inline unless 3+ occurrences

4. **What NOT to reuse (avoid premature abstraction)**
   - [ ] Two views that only *look* similar but have different fields/behaviors → separate components
   - [ ] One-off formatting (a single page) → keep local; extract on second use
   - [ ] Generic CRUD component for ALL entities — MVP entities differ enough; extract per-entity only when a second consumer appears

## Rule of Thumb

**Rule of Two**: extract on the *second* real consumer, not the first. Write the second occurrence inline first, then compare — if they're identical enough, extract; if not, you've learned the right seam for free.

## Common Mistake

**Symptom**: over-abstracted "generic table component" with 12 props that nobody can extend without reading its source.

**Cause**: extraction on first use without understanding the variation.

**Fix**: implement twice, then extract the *stable* core (API layer, auth, envelope) — those are already shared. UI-level extraction waits for the second consumer.

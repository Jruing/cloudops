# Frontend Development Guidelines

> Best practices for frontend development in this project.

---

## Overview

Frontend is a **Vue 3 + Vite + TypeScript** single-page app using Element Plus, Pinia, Vue Router, axios, and xterm.js (WebShell terminal).

**Stack**: Vue 3 (`<script setup>`) · Vite · TypeScript · Element Plus · Pinia · Vue Router · axios · xterm.js + @xterm/addon-fit

**Alias**: `@/` → `src/` (configured in both `vite.config.ts` and `tsconfig.app.json`).

---

## Pre-Development Checklist

Before writing frontend code, ensure:

- [ ] Read `directory-structure.md` — views/stores/api/directives placement
- [ ] Read `component-guidelines.md` — Element Plus + `<script setup>` conventions
- [ ] Read `state-management.md` — Pinia auth/permission patterns
- [ ] Read `type-safety.md` — TS strictness and API typing
- [ ] Read `quality-guidelines.md` — forbidden patterns
- [ ] Run `npm run build` (vue-tsc + vite build) before finishing

## Quality Check

Before declaring frontend work done:

- [ ] `npm run build` passes (vue-tsc type check included)
- [ ] API calls go through `@/api/index.ts` (never raw axios in views)
- [ ] Buttons use `v-permission="'<code>'"` directive
- [ ] No `any` leaks in new code beyond existing view convenience patterns
- [ ] Routes registered in `src/router/index.ts` with meta.permission
- [ ] 401 handling stays in the axios interceptor (not per-view)

---

## Guidelines Index

| Guide | Description | Status |
|-------|-------------|--------|
| [Directory Structure](./directory-structure.md) | views/stores/api/directives layout | Active |
| [Component Guidelines](./component-guidelines.md) | Element Plus, `<script setup>`, forms | Active |
| [Hook Guidelines](./hook-guidelines.md) | Composition helpers, reusable logic | Active |
| [State Management](./state-management.md) | Pinia auth/permission, localStorage | Active |
| [Quality Guidelines](./quality-guidelines.md) | Forbidden patterns, common mistakes | Active |
| [Type Safety](./type-safety.md) | Strict TS, API response typing, axios.d.ts | Active |

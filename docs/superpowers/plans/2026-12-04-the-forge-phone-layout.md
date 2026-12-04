# The Forge — Phone Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make The Forge usable on a phone. Below 760 px wide, it shows one full-height screen at a time, chosen by a bottom tab bar (BUILD / 3D / INFO / LOG). The desktop layout stays unchanged.

**Architecture:** There is one component tree, the same as today. The store gets a `mobileView`, and `App` writes it to `.app[data-mview]`. A new `MobileTabBar` is always rendered but hidden by CSS on desktop. A single `@media (max-width: 760px)` block turns the grid into one column and shows only the area for the active view.

**Tech Stack:** React 19, zustand store (`src/store.ts`), plain CSS (`src/styles/hud.css`), react-three-fiber canvas, vitest.

**Spec (short design, approved by the user 2026-12-04):**
- **Compact top bar:** logo, cost, render-mode switch.
- **Bottom tab bar** with four views:
  - **BUILD:** MissionPanel + PipelineTracker + ProjectList, which scroll. Tapping a project opens it and switches to 3D.
  - **3D:** HoloCanvas fills the screen, with the BottomBar (explode slider, enclosure and X-ray toggles) below it. Controls are touch-sized.
  - **INFO:** InfoPanel at full width. Its tab buttons (PARTS, GUIDE, ASSESS, LEARN, PRIOR, OWNED) become one horizontally scrollable chip row.
  - **LOG:** the log drawer opens at full height. The tab shows a red error badge, using the same count as the desktop LOG button.

The rejected alternative was one long stacked page, because you lose the 3D view as you scroll.

## Global Constraints
- Desktop (> 760 px) must look and behave exactly as before. The CSS goes only inside the media query, plus `.mobile-tabs { display: none }` outside it.
- `.app` uses `height: 100dvh` on phone (iOS address bar). The tab bar pads `env(safe-area-inset-bottom)`. The index.html viewport meta gains `viewport-fit=cover`.
- Every tappable control in the phone layout is at least 40 px tall.
- Keep the boot-diagnostics script in `index.html`. It is already in the working tree and uncommitted; commit it with this work.

## Review Focus
1. **3D view sizing:** switching to 3D after the canvas was hidden (`display:none`) must make it render at full size. r3f's ResizeObserver handles this. Verify, and don't add hacks unless it's broken.
2. **LOG view state:** leaving the LOG view must close the drawer (`setLogOpen(false)`), so desktop isn't left with an open drawer after a resize.
3. **Phone keyboard:** the mission textarea on BUILD must not be hidden by the tab bar when the keyboard opens. Normal flow plus scroll is fine.
4. **Wide content:** long part names and URLs in INFO must wrap or truncate, with no horizontal page scroll.
5. **Rotation:** rotating to landscape on a phone (width > 760) switches to the desktop grid. That's acceptable, and it must not crash.

---

### Task 1: Phone layout

**Files:**
- Modify: `frontend/src/store.ts`. Add `mobileView: 'build' | '3d' | 'info' | 'log'` (default `'build'`) and `setMobileView(v)`, which calls `setLogOpen(v === 'log')` when entering or leaving `log`.
- Create: `frontend/src/hud/MobileTabBar.tsx`. Four buttons, with `aria-pressed` on the active one. The LOG button shows the same unread-error badge as the desktop LOG button in `BottomBar.tsx`; extract a shared selector/hook if needed.
- Modify: `frontend/src/App.tsx`. Set `data-mview={mobileView}` on `.app` and render `<MobileTabBar />` in a new `area-tabs` element.
- Modify: `frontend/src/hud/ProjectList.tsx`. After `openProject`, if `window.matchMedia('(max-width: 760px)').matches`, call `setMobileView('3d')`.
- Modify: `frontend/src/styles/hud.css`. Add the `@media (max-width: 760px)` block.
- Modify: `frontend/index.html`. Add `viewport-fit=cover`.
- Test: `frontend/src/store.mobile.test.ts`.

**Interfaces:**
- Produces: `useForge` state `mobileView` and action `setMobileView(v: MobileView): void`; `export type MobileView = 'build' | '3d' | 'info' | 'log'` from `store.ts`.

- [ ] **Step 1: Write failing store tests** (`store.mobile.test.ts`). The default is `'build'`. `setMobileView('log')` makes `logOpen === true`. Then `setMobileView('3d')` makes `logOpen === false` and `mobileView === '3d'`.
- [ ] **Step 2:** Run `npx vitest run src/store.mobile.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement the store, MobileTabBar, App, ProjectList and CSS.** In the CSS, `.app` becomes `grid-template-columns: 1fr; grid-template-rows: auto minmax(0,1fr) auto auto;` with areas `top / main / bottom / tabs`. `.area-left`, `.area-center` and `.area-right` all use `grid-area: main` and are hidden unless `[data-mview]` selects them:
  - `build` → left
  - `3d` → center + `.area-bottom`
  - `info` → right
  - `log` → center with `.log-drawer` at 100% height

  `.area-bottom` shows only in `3d`. The top bar hides secondary text (the project title and clock if crowded). The InfoPanel tabs become a single scrollable row.
- [ ] **Step 4:** Run `npx vitest run`, then `npx tsc -b`. Expected: all pass, with 0 errors.
- [ ] **Step 5: Visual check.** The lead does this in the browser pane at the mobile preset (375×812) for each view, plus desktop at 1440 wide unchanged. It uses `?sample=1` to have a project without the backend.
- [ ] **Step 6: Commit.** Run `git add` with the files above plus `frontend/index.html` and this plan, then commit with the message `feat(frontend): phone layout with bottom tab bar`.

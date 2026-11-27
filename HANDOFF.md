# Handoff

## Where this is going
- Help people in Berlin with Urban Sports Club (USC) and Wellpass find classes and places they can book together; also courts/pools/gyms where one pass gets you in, Wellpass Plus1 places (Plus1 = separate membership for one invited person, valid at ~90% of partners), discounts and external booking links.
- Simple static GitHub Pages app (https://phiosin.github.io/urban-pass/), mobile first. Berlin is the scope; Hamburg/Munich only for statistics.

## Last step
- _Claude — 2026-11-27_: landing design: Space Grotesk (self-hosted, assets/vendor), subtitle "Don’t let different passes hold you back. Exercise together.", names above bubbles appear with each bubble, green shining overlap with sparkles (no "both" text), plain "Find classes" button. Before: landing shows two animated bubbles (`vennHtml()` + `animateBubbles()`, ~0.5 s grow, yellow overlap): Urban Sports M = plan "Classic" in Urban Sports data (S/M/L/XL = Essential/Classic/Premium/Max) vs Wellpass; claim below uses the same sets (15%). Earlier: Venn with Max/Essential, fed by new `totals.usc_plans` / `totals.shared_plans` from each data build. All visible "USC"/"Urban Sports Club" text renamed to "Urban Sports" (`platformName()` for the "USC" platform code).
- _Claude — 2026-11-27_: setup asks for two personas, "You have" and "Your friend has" (Wellpass / Wellpass Plus1 / Urban Sports Club; USC plan for whoever has USC). `combo(me, friend)` + `applyCombo()` map the pair to a mode: Wellpass+USC = both schedules; Plus1+USC = same, Plus1 studios only; Wellpass/Plus1+Plus1 = `plus1Mode()`; same pass twice = disabled with a note. Stored as `urbanpass.me` / `urbanpass.friend`.
- _Claude — 2026-11-27_: "Your friend has: Urban Sports Club / Wellpass Plus1" in the setup. Plus1 mode (`plus1Mode()`, `renderMapPlus1`, `renderClassesPlus1`, `renderStudiosPlus1`, `openWp`) shows all Wellpass Plus1 studios (`index.wp_plus1`, 744) and Wellpass app classes there (`day.wp`). The data build fetches Wellpass sessions for all Plus1 in-app studios too. Fixed wrong copy: Plus1 is a separate membership, not "bring a guest".
- _Claude — 2026-11-27_: refresh workflow now scheduled every 2 days (7 days ahead) with a guard that fails if the Wellpass check was skipped.
- _Claude — 2026-10-23_: fixed blank map after "back" + new search (Leaflet stayed bound to the removed .up-map; renderMap now recreates it). Map library bundled in assets/vendor (CDN only as fallback), OSM tile fallback to tile.openstreetmap.de, on-screen error bar (showError). Also: map pins now appear as the "filtered out" pop-up fades (showFunnel(res, done)); a search with no results returns to the setup with a notice (showSetup({noResults})); "+1 only" verified working. Earlier the same day: fixed "Couldn't load this day" on every day. The landing rewrite had deleted `summaryText()`/`timeRuleText()` in `app.js`; `render()` threw and `selectDay()` showed the error as a failed download. Restored the helpers; `selectDay()` now only says "couldn't load" when the download fails (draw errors go to the console). Added `dev/serve.mjs` (Node preview server) because `uv`/Python stopped running in this shell.
- Before that (2026-10-22/23): landing page (16% claim, Kreuzberg-style `assets/landing-bg.svg`), setup screen (several activities, USC plan, +1 only, day, optional time rule), full-screen map with back button, "filtered out" pop-up, 3-city stats (`urbanpass/stats_cities.py` → `data/stats.json`).

## Current state
- Flow: landing → setup (`showSetup`) → map; settings cached in localStorage (`urbanpass.*`).
- Data: `wordpress/urban-pass/data/` (7 days + `stats.json`) is refreshed by the scheduled Action every 2 days; locally `python -m urbanpass --days 7`.
- Courts: all 58 have coordinates (USC-only ones via `usc.locations()` / studios-map).
- `urbanpass/http.py` uses a cookie session; `usc.use_city(id)` switches city (USC ignores `city_id` in list URLs).

## Next steps
1. Optional: AI/MCP hookup, see `docs/mcp-plan.md` (user said "not now").
2. Consider a tiny smoke test (node) that loads `app.js` with sample data and calls `render()` for each tab, so a missing helper is caught before deploy.

## Problems so far
- Any code path that rebuilds root.innerHTML (showSetup, shell) detaches the Leaflet map; renderMap checks M.map.getContainer(). Never report drawing errors as "couldn't load" (that hid two bugs).
- Big string/slice patches of `app.js` can silently delete neighbouring functions; check with `node --check` AND for undefined calls before pushing.
- In the Claude shell, `uv run … python` and the uv Python exited 127/2 silently on 2026-10-23; patches "applied" but nothing was written. Verify edits with grep. Use `node dev/serve.mjs 8766` for the preview.
- Matcher has a few false matches; Padel City Wellpass deal is ¼ of the 90-min court rent (not ½).
- Unofficial endpoints can change; Wellpass token only in `.secrets/wellpass.json` (never read/print).

## Decisions
- Hosting: GitHub Pages; WordPress.com Premium can't run the app, so don't suggest plugin deployment unless the plan is upgraded.
- Data refresh: scheduled every 2 days + on demand (Actions → "Refresh class data"); needs secret `WELLPASS_REFRESH_TOKEN`; fails loudly if Wellpass login expired.
- Landing claim uses all studios on either app as base (16% Berlin); Berlin kept because Hamburg (28%) / Munich (26%) overlap more.
- Courts/pools/gyms use "access mode": places where at least one pass gets you in, with an ⓘ coverage panel.
- Plus1 = `membershipTypes` has `PLUS_1` or `qualitrainPlusOneGym`.

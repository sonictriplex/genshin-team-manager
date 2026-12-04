# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Genshin Impact team & build manager: a single-page web app (German UI) where logged-in users assemble teams of up to 4 characters and store per-character builds (level, constellation, weapon, artifact sets, artifact substats, talents).

There is no build step or linter, and the app itself has no dependencies. The app is plain PHP + a single static `index.html`, served by a PHP-capable web server (Apache/nginx + PHP-FPM) with MySQL/MariaDB. For quick local testing: `php -S localhost:8000` from the repo root (needs the MySQL database configured in `api/db.php`). Syntax-check PHP with `php -l api/<file>.php`. Frontend tests live in `tests/` (`frontend.test.js`) (Node + jsdom, own `package.json`, not deployed): `cd tests && npm install && npm test`.

## Architecture

**Frontend — `index.html`** (everything in one file): Tailwind via CDN (theme colors configured inline in `tailwind.config`), custom `GenshinFont` from `assets/zh-cn.ttf`, and one inline `<script>` holding all app logic. Key global state: `availableCharacters/Weapons/Artifacts` (master data), `savedTeams` (object keyed by team name), `currentTeamMembers` (array of `{character, saved}`), `activeDetailIndex`. Rendering is done by building HTML strings and assigning `innerHTML` — every DB/user value inserted that way must go through `escapeHtml()`. Clicks in the character/weapon picker tables use event delegation on `tr[data-name]` rather than inline `onclick` with names.

- Absolute paths are assumed: `API_BASE = '/api'`, `IMAGE_BASE = '/assets/images'` — the app must be served from the web root. In this monorepo `web/assets` is a symlink to `../shared/assets` (resolve it when deploying, e.g. `rsync -rL`).
- Character/weapon icons are resolved by name in `getIconUrl()`: lowercase, spaces → `_`, apostrophes/quotes/hyphens stripped, anything from `(` on dropped, `.png` appended (e.g. "Hu Tao" → `characters/hu_tao.png`; weapons live in `weapons/`, UI images in `ui/`). New images in `assets/images/<type>/` must follow this convention.
- Artifact slots are German: `Blume, Feder, Sanduhr, Kelch, Krone`; substats come from `SUBSTAT_OPTIONS`. Placeholder select values start with `—` (e.g. `"— Keiner —"`).
- Before saving, `syncActiveDetailStats()` pulls the open detail form into state and `normalizeMember()` guarantees `artifact_stats` is an object, never an array.

**Backend — `api/*.php`** (JSON endpoints, no framework, PDO with exceptions and native prepared statements):
- `db.php` — creates `$pdo`; included by every endpoint. Credentials come from env vars `DB_HOST/DB_NAME/DB_USER/DB_PASS/DB_CHARSET` (take precedence) or `api/config.local.php` (git-ignored; template in `api/config.example.php`).
- Error responses never include `$e->getMessage()`; details go to `error_log()`, the client gets a generic German message.
- `auth_check.php` — starts the session (7-day cookie, `Secure` only when HTTPS incl. `X-Forwarded-Proto`) and provides `current_user()` / `require_login()` (401 or returns `user_id`). A valid token takes precedence over the session (and then no session/cookie is started). The token is read from `Authorization: Bearer <token>` or, as a fallback, from `X-Auth-Token: <token>` — many hosts (nginx + PHP-FPM) drop the Authorization header before PHP, custom headers always arrive; an invalid token means "not logged in", with no fallback to the session. Endpoints must `require_once db.php` before `auth_check.php` (the token lookup uses `$pdo`).
- `auth.php?action=status|register|login|logout|delete_account` — session-based auth; `logout` and `delete_account` are POST-only (`delete_account {password}` re-checks the password, rate-limited like login, answers 403 for a wrong one, and deletes the user with teams, members, builds and tokens in one transaction); `session_regenerate_id` on login/register. `?action=token` (POST `{username, password, device?}`) issues an API token for apps (90 days, max 10 per user, only the SHA-256 hash is stored in `api_tokens`); `logout` with a Bearer token revokes it. Schema: `schema.sql` (derived from the queries, verify against production) and `migrations/`.
- `rate_limit.php` — brute-force protection for `auth.php` (login, token, register): counts attempts in `auth_attempts` (hashed IP/username), blocks with HTTP 429 + `Retry-After`. Client IP comes from `REMOTE_ADDR`, or `X-Real-IP`/`X-Forwarded-For` only when `REMOTE_ADDR` is a private/loopback address (own proxy); if the client cannot be determined there is no per-IP limit. It fails open: a missing table or DB error never blocks a login. Limits are constants at the top of the file; tests are `tests/rate_limit_test.php` and `tests/api_rate_limit.sh` (local DB only).
- `characters.php`, `weapons.php`, `artifacts.php` — read-only master data lists (public, no login required).
- `teams.php` — per-user, requires login. `GET` returns `{teamName: [{character, saved}, ...]}`; `POST {name, members}` upserts the team and replaces its members in one transaction; `POST {order: [teamName, ...]}` saves the team order (`teams.position`; new teams go to the end, `GET` and `transfer.php` sort by `position, id`); `DELETE ?name=` deletes by name.
- `builds.php` — per-user, requires login. `POST {name, ...build}` saves one character's build without a team (used by "Meine Figuren" → "+ Figur hinzufügen" and the detail page's "Build speichern"); the name must exist in `characters`. `DELETE ?name=` removes the build and the character from all of the user's teams (one transaction; 404 if no build existed). The upsert is `save_user_character()` in `helpers.php`, shared with `teams.php`.
- `transfer.php` — per-user import/export (`GET` = JSON download, `POST {mode: merge|replace, data}` = import in one transaction). The file format (`format: genshin-team-manager`, `version`, `builds`, `teams`) is shared with the desktop app's "Datei" menu — keep both sides in sync. `helpers.php` holds `clamp_int`, `clean_set`, `normalize_artifact_stats` shared by `teams.php` and `transfer.php`.

**Data model** (MySQL, `schema.sql` is derived from the queries — verify against production): `users`, `characters`, `weapons`, `artifacts` (master data), `teams (user_id, name, position)` with UNIQUE `(user_id, name)`, `team_members (team_id, char_name, slot_order)`, and `user_characters` keyed UNIQUE on `(user_id, char_name)`. Important consequence: **builds are stored per user + character, not per team** — editing a character's build in one team changes it in every team of that user. `artifact_stats_json` holds `{slotName: {..., substats: [{stat, val} ×4]}}`; `normalize_artifact_stats()` in `teams.php` also migrates the legacy `"KT% + 3.9"` string format. Team members are joined to master data by `char_name`, not by id.

## Conventions

- Version: the web app has its own version (shown in the About dialog (user menu → "Über") as `#webVersion`, history in the top-level `CHANGELOG.md` under "Web x.y.z"). Bump both together; a frontend test compares them.
- UI text, error messages and code comments are in German; keep it that way.
- API responses use `json_encode(..., JSON_UNESCAPED_UNICODE)` and `{"error": "..."}` with an HTTP status code on failure. Empty PHP arrays that the frontend expects as objects must be emitted as `new stdClass()`.
- Server-side input is clamped/validated in `teams.php` (`clamp_int`, `clean_set`, max 4 members, duplicates skipped) — keep these limits in sync with the frontend inputs.

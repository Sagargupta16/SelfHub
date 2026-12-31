# CLAUDE.md

> Stacks on the workspace root `CLAUDE.md`, which loads by itself. Only what the code does not show.

Personal MCP server that keeps notes, preferences, snippets and tasks in MongoDB and serves them to any MCP client over stdio. Public. Nothing is deployed: the client launches it locally or through `docker compose`.

## Run and check

```
pnpm install          # also builds (prepare script)
pnpm check            # type checks, builds, then drives build/index.js over stdio against an in-memory MongoDB
pnpm dev
pnpm demo             # three server processes sharing one in-memory MongoDB
```

The first test run downloads `mongod`. The server speaks MCP on stdio, so curl cannot reach it: check it with `pnpm test` or an MCP client.

`pnpm seed` and `pnpm quick-start` delete every memory and context in `MONGODB_URI` (default `mongodb://localhost:27017/selfhub`) before loading the samples.

`python scripts/build_pictures.py` draws the pictures of the README (`docs/readme/*.svg`), never edit those by hand. It checks the commands, tool names and some stored texts and answers against `src/`, `scripts/demo.ts`, `package.json` and `README.md`, and stops when one of those no longer matches. It does not check the alt texts in `README.md`.

## Not visible in the code

- Not on npm or the MCP Registry yet (checked 2026-12-29). `release.yml` publishes on a `v*` tag, but the first npm release has to be published by hand before the trusted publisher can be added (README, Development).
- A release bumps `package.json`, both versions in `server.json` and the README roadmap heading together.
- `pnpm audit --audit-level=high` in CI is the vulnerability gate: Dependabot alerts have missed advisories in the pnpm 12 lockfile.

## Gotchas

- Overrides and `allowBuilds` live in `pnpm-workspace.yaml`; pnpm 12 ignores the `pnpm` field in `package.json`.

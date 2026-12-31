# SelfHub MCP Server

[![CI/CD Pipeline](https://github.com/Sagargupta16/SelfHub/actions/workflows/ci.yml/badge.svg)](https://github.com/Sagargupta16/SelfHub/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

One memory for all your AI clients. SelfHub is an [MCP](https://modelcontextprotocol.io/) server that keeps your notes, preferences, code snippets and tasks in your own MongoDB, so what you tell Claude Desktop, Claude Code can look up later, and so can Codex, VS Code and every other MCP client on your machine.

<p>
<picture>
  <source media="(max-width: 1011px) and (prefers-color-scheme: dark)" srcset="docs/readme/install-dark-phone.svg">
  <source media="(max-width: 1011px)" srcset="docs/readme/install-light-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/install-dark.svg">
  <img src="docs/readme/install-light.svg" width="880" alt="Left, a terminal: git clone, pnpm install, which also builds the server, and claude mcp add. Then claude mcp list says Connected, and there are 9 new tools, among them store_memory, search_memories and activate_context. Right, Claude Code: someone says, remember that I prefer dark mode. store_memory is called with that text and the category personal, and SelfHub answers: Memory stored successfully, with the id mem_3e20a01b and the type long-term.">
</picture>
</p>

You need [Node.js](https://nodejs.org/) 24 or later, [pnpm](https://pnpm.io/installation) and a [MongoDB on `localhost`](#mongodb).

```bash
git clone https://github.com/Sagargupta16/SelfHub
cd SelfHub
pnpm install
claude mcp add selfhub --scope user --env MONGODB_URI=mongodb://localhost/selfhub -- node "$PWD/build/index.js"
claude mcp list
```

`pnpm install` also builds the server, and the last command should say `Connected`. Then talk as always: "remember that I prefer dark mode". Another client needs [one command or one config entry](#install) of its own.

**[How it works](#how-it-works) | [Tools](#tools) | [Install for your client](#install) | [Your data](#your-data) | [Troubleshooting](#troubleshooting) | [Not built yet](#roadmap)**

## How It Works

<p>
<picture>
  <source media="(max-width: 1011px) and (prefers-color-scheme: dark)" srcset="docs/readme/how-it-works-dark-phone.svg">
  <source media="(max-width: 1011px)" srcset="docs/readme/how-it-works-light-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/how-it-works-dark.svg">
  <img src="docs/readme/how-it-works-light.svg" width="880" alt="1. Claude Desktop calls store_memory with the content: I use pnpm for every JavaScript project, never npm or yarn. The answer is: Memory stored successfully, id mem_91430bf6. 2. MongoDB keeps it as a document, next to an older one. Claude Desktop closes and its server stops. The document stays. 3. Claude Code, with its own server, calls search_memories with the query pnpm and gets the same text back, relevance high, score 0.56, total 1.">
</picture>
</p>

1. **Every client starts its own SelfHub.** The client launches the server and talks to it over stdin and stdout. No port is opened, and the server stops when the client closes.
2. **All of them use the same MongoDB.** What one client stores is there for the next one. Nothing has to be synced.
3. **You write in plain words, the model picks the tool.** "Remember that ..." becomes `store_memory`, "what did I say about ..." becomes `search_memories`.
4. **Search matches words, not meaning.** It looks in the content and the title. A search for "package manager" finds the memory in the picture only if you gave it a title like "Package manager".

<details>
<summary><b>See it without a client or a MongoDB</b></summary>

```bash
pnpm demo
```

It starts a throwaway MongoDB in memory and three server processes, one after the other, under the names of three clients. What the first one stores, the next two recall. It never touches `MONGODB_URI`. The first run downloads a MongoDB binary. The picture above shows two of these calls. Real output, the IDs are new on every run:

```text
[claude-desktop] store_memory {"content":"I use pnpm for every JavaScript project, never npm or yarn","category":"personal","tags":["preferences","tooling"],"importance":5}
  -> stored mem_82999450

[claude-desktop] store_memory {"content":"API responses use camelCase keys and ISO 8601 dates","category":"projects","tags":["api"]}
  -> stored mem_3a5e013b

[claude-desktop] create_context {"name":"Billing API","type":"project","memoryIds":["mem_3a5e013b"]}
  -> created ctx_a630b0e2

[claude-code] search_memories {"query":"pnpm"}
  -> 1 result: "I use pnpm for every JavaScript project, never npm or yarn" (score 0.56, relevance high)

[vscode-copilot] activate_context {"id":"ctx_a630b0e2"}
  -> Billing API, 1 memory: "API responses use camelCase keys and ISO 8601 dates"

[vscode-copilot] get_stats {}
  -> 2 memories (personal 1, projects 1), 1 context
```

</details>

<details>
<summary><b>The parts, as a diagram</b></summary>

Every tool call goes through a thin service layer into MongoDB.

```mermaid
flowchart LR
    subgraph Clients["MCP clients"]
        CD[Claude Desktop]
        CC[Claude Code]
        VS[VS Code Copilot]
    end
    subgraph SelfHub["SelfHub (Node.js, stdio)"]
        IDX["src/index.ts<br/>9 tool schemas + dispatcher"]
        MS[memory.service.ts]
        CS[context.service.ts]
        ST["mongodb-storage.ts<br/>Mongoose models"]
    end
    DB[("MongoDB<br/>memories + contexts<br/>text index")]
    CD & CC & VS -- "JSON-RPC over stdio" --> IDX
    IDX --> MS & CS
    MS & CS --> ST
    ST --> DB
```

</details>

<details>
<summary><b>Design decisions</b></summary>

- **stdio transport, no HTTP port** - the client owns the process lifetime, nothing listens on the network, and stdout is reserved for JSON-RPC (all logs go to stderr).
- **MongoDB does the work** - `search_memories` runs one query that combines a `$text` index with the category, type and tag filters, ranks by `textScore` and returns that score. `list_memories` sorts, skips and limits in MongoDB, so only one page crosses the wire. Indexes are built before the server accepts calls, so the first search on a new database works.
- **Contexts as a second collection** - a context stores memory IDs and each memory stores its `contextId`. `activate_context` loads a project's memories with a single `$in` query and only one context is active at a time. Unknown IDs are never linked, and `delete_memory` pulls the ID out of every context, so `memoryCount` stays accurate.
- **Plays by the stdio lifecycle** - when the client closes stdin, the server closes its MongoDB connection and exits instead of lingering.
- **Readable IDs** - `mem_xxxxxxxx` and `ctx_xxxxxxxx` IDs are easy for a model to quote back in follow-up tool calls.

</details>

## Tools

A **memory** is one piece of text with a category, tags and an importance. A **context** is a named group of memories, for example a project.

| Tool | What it does | Parameters (required in bold) |
| --- | --- | --- |
| `store_memory` | Stores one memory and returns its ID | **`content`**, `title`, `category`, `type`, `tags`, `importance`, `contextId` |
| `search_memories` | Finds memories by the words in their content and title, best match first | **`query`**, `category`, `type`, `tags`, `limit` (10) |
| `list_memories` | Lists memories, newest first | `category`, `type`, `tags`, `contextId`, `limit` (50), `offset` (0) |
| `retrieve_memory` | Returns one memory in full | **`id`** |
| `delete_memory` | Deletes one memory and takes it out of its contexts | **`id`** |
| `create_context` | Creates a context, with memories in it if you like | **`name`**, **`type`**, `description`, `tags`, `memoryIds` |
| `activate_context` | Makes one context the active one and loads its memories | **`id`** |
| `list_contexts` | Lists contexts | `type`, `active` |
| `get_stats` | Counts memories by type and category, contexts, and the ten most used tags | none |

<details>
<summary><b>Values, defaults and limits</b></summary>

| Parameter | Values |
| --- | --- |
| `category` | `personal`, `professional`, `learning`, `projects`, `conversations`, `documents`, `code`, `tasks`, `contacts`, `timeline`, `custom` (default) |
| `type` of a memory | `short-term`, `long-term` (default), `contextual`. It is a label to filter by: nothing expires. |
| `type` of a context | `project`, `conversation`, `topic`, `temporal` |
| `importance` | 1 to 5, default 3 |
| `tags` as a filter | A memory with any of the tags matches |

- A search result has a `score` (MongoDB's `textScore`, the results are sorted by it) and a `relevance`: `high`, `medium` or `low`. The relevance comes from the importance you gave the memory, not from the match.
- Search shows the first 150 characters of a memory, `list_memories` and `activate_context` the first 100. `retrieve_memory` returns all of it.
- `content` holds up to 50,000 characters, a title 200, a tag 50, the name of a context 100 and its description 500.
- There is no tool to edit a memory: delete it and store it again. There is none to delete a context either.

</details>

<details>
<summary><b>Things to say</b></summary>

Preferences and notes:

```text
Remember that I use pnpm for package management
Store as learning: vector embeddings represent text as numerical arrays. Tag it "embeddings"
Search my learning memories for "embeddings"
Show me memories tagged with typescript
```

A project:

```text
Create a new context called "Billing API" for project type
Store in the Billing API context: API responses use camelCase keys
Activate the Billing API context
List all my project contexts
```

Code snippets and housekeeping:

```text
Store this code snippet with the title "sum helper": const sum = (a, b) => a + b
Search my code for "sum"
Delete memory mem_91430bf6
Show me my memory statistics
```

</details>

## Install

Get the server once, then add it to each client you use. In the examples, replace `/absolute/path/to` with your folder. On Windows, write the path with forward slashes (`C:/path/to/SelfHub/build/index.js`) or double every backslash.

### MongoDB

SelfHub needs one it can reach. If `mongodb://localhost/selfhub` already works for you, skip this.

<details>
<summary><b>Start one with Docker</b></summary>

```bash
docker compose up -d mongo
```

Run it in the `SelfHub` folder, after the `git clone` under [The Server](#the-server). You get MongoDB on `localhost:27017`, open to your own machine only, with its data in the `selfhub-data` volume. If a local `mongod` already uses port 27017, stop it first.

</details>

<details>
<summary><b>Use another one</b></summary>

[Install MongoDB](https://www.mongodb.com/docs/manual/installation/), or use one that runs somewhere else. Put its connection string in `MONGODB_URI` in the commands below, with quotes around it (`--env "MONGODB_URI=<your connection string>"`), because `?` and `&` mean something to the shell. The database name is the part after the host and before any `?`. Without one, MongoDB uses `test`.

</details>

### The Server

```bash
git clone https://github.com/Sagargupta16/SelfHub
cd SelfHub
pnpm install
```

This also builds it to `build/index.js`. After a `git pull`, run `pnpm install` and `pnpm build` again.

### Your Client

<details open>
<summary><b>Claude Code</b></summary>

In the `SelfHub` folder, in bash, zsh or PowerShell:

```bash
claude mcp add selfhub --scope user --env MONGODB_URI=mongodb://localhost/selfhub -- node "$PWD/build/index.js"
claude mcp list
```

`--scope user` gives you SelfHub in every project. Without it, Claude Code adds the server only for the folder you are in. Remove it with `claude mcp remove selfhub --scope user`. ([Docs](https://code.claude.com/docs/en/mcp))

</details>

<details>
<summary><b>Claude Desktop</b></summary>

In the settings, open **Developer**, then **Edit Config**. That opens `claude_desktop_config.json`:

- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "selfhub": {
      "command": "node",
      "args": ["/absolute/path/to/SelfHub/build/index.js"],
      "env": { "MONGODB_URI": "mongodb://localhost/selfhub" }
    }
  }
}
```

Quit Claude Desktop completely and start it again. ([Docs](https://modelcontextprotocol.io/docs/develop/connect-local-servers))

</details>

<details>
<summary><b>VS Code and GitHub Copilot CLI</b></summary>

Both read `~/.copilot/mcp-config.json`. With the Copilot CLI, one command in the `SelfHub` folder writes it:

```bash
copilot mcp add selfhub --env MONGODB_URI=mongodb://localhost/selfhub -- node "$PWD/build/index.js"
```

Without the CLI, put this into the file, or add it in VS Code with **MCP: Add Server** from the Command Palette:

```json
{
  "mcpServers": {
    "selfhub": {
      "type": "stdio",
      "command": "node",
      "args": ["/absolute/path/to/SelfHub/build/index.js"],
      "env": { "MONGODB_URI": "mongodb://localhost/selfhub" },
      "tools": ["*"]
    }
  }
}
```

A `.vscode/mcp.json` with a `servers` object belongs to VS Code's older Local harness, which [Microsoft removes in February 2027](https://code.visualstudio.com/docs/agents/reference/mcp-configuration). ([VS Code docs](https://code.visualstudio.com/docs/agent-customization/mcp-servers), [Copilot CLI docs](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers))

</details>

<details>
<summary><b>Codex</b></summary>

In the `SelfHub` folder:

```bash
codex mcp add selfhub --env MONGODB_URI=mongodb://localhost/selfhub -- node "$PWD/build/index.js"
```

It writes this to `~/.codex/config.toml`, which the Codex CLI, its IDE extension and the ChatGPT desktop app share:

```toml
[mcp_servers.selfhub]
command = "node"
args = ["/absolute/path/to/SelfHub/build/index.js"]

[mcp_servers.selfhub.env]
MONGODB_URI = "mongodb://localhost/selfhub"
```

([Docs](https://learn.chatgpt.com/docs/extend/mcp))

</details>

<details>
<summary><b>Grok Build (formerly Cursor)</b></summary>

Its folder is still called `.cursor`. Put this into `~/.cursor/mcp.json` for all projects, or into `.cursor/mcp.json` for one:

```json
{
  "mcpServers": {
    "selfhub": {
      "type": "stdio",
      "command": "node",
      "args": ["/absolute/path/to/SelfHub/build/index.js"],
      "env": { "MONGODB_URI": "mongodb://localhost/selfhub" }
    }
  }
}
```

([Docs](https://docs.grok.com/build/agents-window/mcp))

</details>

<details>
<summary><b>Another MCP client</b></summary>

Any client that starts local (stdio) servers works. It needs the command `node`, one argument, the absolute path of `build/index.js`, and the environment variable `MONGODB_URI`.

</details>

<details>
<summary><b>Everything in Docker, without Node.js</b></summary>

```bash
git clone https://github.com/Sagargupta16/SelfHub
cd SelfHub
docker compose build selfhub
docker compose up -d mongo
claude mcp add selfhub --scope user -- docker compose -f "$PWD/docker-compose.yml" run --rm -T selfhub
```

The client starts a container for each session and removes it afterwards. Compose starts the MongoDB when it is not running. Another client gets the same command, `docker`, with the arguments after it.

</details>

<details>
<summary><b>From npm, after the first release</b></summary>

`selfhub-mcp-server` is not on npm yet. Once it is, this replaces the clone:

```bash
claude mcp add selfhub --scope user --env MONGODB_URI=mongodb://localhost/selfhub -- npx -y selfhub-mcp-server
```

</details>

Checked on 2026-12-31 on Windows: Claude Code 2.1.358 connected to the server. Codex 0.169.1 and Copilot CLI 1.0.129 accepted the commands and wrote the entries shown. The entries for Claude Desktop and Grok Build are from their documentation. The Docker image is not tested on that machine: [CI](.github/workflows/ci.yml) builds it and checks that it answers.

## Your Data

- **Where it is**: in the `memories` and `contexts` collections of the database that `MONGODB_URI` names. SelfHub sends it nowhere else. Your AI client reads what it asks for, as with everything you type.
- **It is plain text.** SelfHub does not encrypt it, so do not store passwords or keys.
- **Set `MONGODB_URI` in the client's config**, as in the examples. A `.env` file in the `SelfHub` folder is only read when the server starts in that folder. Claude Code starts it in the project you work in: if that project has a `.env` with its own `MONGODB_URI`, SelfHub would use that database. A value in the client's config always wins. Without any value, it is `mongodb://localhost:27017/selfhub`.

<details>
<summary><b>Sample data, for an empty database only</b></summary>

`pnpm seed` **deletes every memory and context** in the database, then loads samples. It uses `MONGODB_URI` from the environment or from `.env` in the `SelfHub` folder.

Six memories:

1. **mem_sample_001** - Dark mode UI preference (personal)
2. **mem_sample_002** - TypeScript best practice (professional)
3. **mem_sample_003** - MongoDB basics (learning)
4. **mem_sample_004** - Documentation update task (tasks)
5. **mem_sample_005** - NPM commands quick reference (code)
6. **mem_sample_006** - SelfHub project overview (projects)

Two contexts:

1. **ctx_sample_001** - SelfHub Development (project)
2. **ctx_sample_002** - Personal Preferences (topic)

With Docker: `docker compose run --rm -T selfhub build/seed.js`. It deletes in the same way.

</details>

## Troubleshooting

<details>
<summary><b>The client says that SelfHub failed to connect</b></summary>

Most often MongoDB is not running. The server waits 30 seconds for it, then stops. Start it by hand to see the reason. If your client's config has another `MONGODB_URI` than the default, set the same one in your shell first:

```bash
node /absolute/path/to/SelfHub/build/index.js
```

`Connected to MongoDB` and `Available tools: 9` mean that it works (stop it with `Ctrl+C`). `MongoDB connection error` means that nothing answers at `MONGODB_URI`. `Cannot find module` means that the path is wrong or the build is missing: run `pnpm build`.

</details>

<details>
<summary><b>Claude Desktop does not show it</b></summary>

- The path has to be absolute, with forward slashes or double backslashes, and the JSON has to be valid.
- Quit Claude Desktop completely, on Windows from the system tray too, and start it again.
- Read `mcp-server-selfhub.log` in the log folder: `%APPDATA%\Claude\logs` on Windows, `~/Library/Logs/Claude` on macOS, `~/.config/Claude/logs` on Linux.

</details>

<details>
<summary><b>VS Code does not show the tools</b></summary>

- Run **MCP: List Servers** from the Command Palette, pick `selfhub` and choose **Show Output**.
- In the chat, **Copilot** has to be the selected session target: that is what reads `~/.copilot/mcp-config.json`.
- More in [Manage and troubleshoot MCP servers](https://code.visualstudio.com/docs/agents/run/manage-mcp-servers).

</details>

<details>
<summary><b>It does not find what I stored</b></summary>

- Search matches whole words and their simple forms ("package" finds "packages"), in the content and the title only. Tags are filters. Ask for the list instead: "list my personal memories".
- If the list is empty too, this client uses another database. Compare `MONGODB_URI` in the config of both clients.

</details>

<details>
<summary><b>The build fails</b></summary>

Check `node --version` (24 or later), then start clean:

```bash
pnpm clean
pnpm install
pnpm build
```

If that does not help, delete the `node_modules` folder and run the last two again.

</details>

## Development

```bash
pnpm install
pnpm check
```

`pnpm check` runs the type checks, the build and the tests, the same as CI. It needs no MongoDB of your own.

<details>
<summary><b>All scripts</b></summary>

| Command | What it does |
| --- | --- |
| `pnpm dev` | Runs the server from source and restarts it on changes |
| `pnpm check` | Type checks, build and tests in one command |
| `pnpm typecheck` | Type checks only |
| `pnpm build` | Compiles to `build/` |
| `pnpm watch` | Compiles on every change |
| `pnpm start` | Starts the built server |
| `pnpm test` | Builds, then runs the end-to-end tests |
| `pnpm demo` | Three clients, one in-memory MongoDB |
| `pnpm clean`, `pnpm reset` | Deletes `build/`; `reset` also builds again |
| `pnpm seed`, `pnpm quick-start` | Loads the sample data. **Both delete everything in the database first.** |

`pnpm dev`, `pnpm start` and `pnpm seed` run in the repo folder, so they read `.env` there. Make one with `cp .env.example .env`. The server waits for MCP messages on stdin: to talk to it you need an MCP client.

</details>

<details>
<summary><b>Tests and CI</b></summary>

`pnpm test` builds the server, then runs the end-to-end tests with `node:test`. Each test spawns `build/index.js` as a real stdio child process, connects with the official MCP SDK client, and runs against a throwaway MongoDB from `mongodb-memory-server` (downloaded on first run). They cover the tool contract (no-argument calls, filters, pagination, context membership, delete cleanup, error results), the first search on a new database, clean exit on stdin close, and two clients sharing one database.

CI runs `pnpm install --frozen-lockfile --ignore-scripts`, `pnpm audit --audit-level=high` and `pnpm check` on every push to `main` and every pull request. It also builds the Docker image and checks that it answers an MCP `initialize` over stdio.

[Renovate](https://docs.renovatebot.com/) keeps the dependencies up to date, see `renovate.json`.

</details>

<details>
<summary><b>Project structure</b></summary>

```text
SelfHub/
├── src/
│   ├── index.ts              # Main MCP server
│   ├── seed.ts               # Sample data seeder
│   ├── db/                   # Database layer
│   │   ├── connection.ts
│   │   └── schemas.ts
│   ├── models/               # TypeScript type definitions
│   │   ├── memory.model.ts
│   │   ├── context.model.ts
│   │   └── index.ts
│   ├── services/             # Business logic layer
│   │   ├── memory.service.ts
│   │   └── context.service.ts
│   └── storage/              # Storage implementation
│       └── mongodb-storage.ts # MongoDB persistent storage
├── test/                     # End-to-end tests (MCP SDK client + mongodb-memory-server)
│   ├── harness.ts
│   └── server.test.ts
├── scripts/
│   ├── demo.ts               # pnpm demo: three clients, one memory
│   └── build_pictures.py     # Draws the pictures of this README
├── docs/readme/              # The pictures
├── build/                    # Compiled JavaScript output
├── Dockerfile                # Production image (node:26-alpine)
├── docker-compose.yml        # MongoDB + server
├── server.json               # MCP Registry metadata
├── .env.example              # Environment variable template
├── package.json
├── tsconfig.json
└── README.md
```

</details>

<details>
<summary><b>Releases</b></summary>

Pushing a `v*` tag runs [`.github/workflows/release.yml`](.github/workflows/release.yml): it checks that the tag, `package.json` and `server.json` versions match, runs the audit and `pnpm check`, publishes to npm with trusted publishing (OIDC, no token in secrets), and publishes `server.json` to the [MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.Sagargupta16/selfhub`. Re-running a tag skips the npm step when that version is already on npm.

The first release needs a one-time npm setup, because npm's [trusted publisher docs](https://docs.npmjs.com/trusted-publishers) only describe adding one from an existing package's settings page: publish `0.3.0` once from a local checkout with `npm publish --access public`, then add `Sagargupta16/SelfHub` and `release.yml` as the trusted publisher under the package's Settings on npmjs.com, and push the `v0.3.0` tag so the workflow publishes `server.json` to the MCP Registry. Later versions publish from the tag alone.

</details>

## Roadmap

### Current Version (v0.3.0)

Everything above works today. The [changelog](CHANGELOG.md) has the history. The npm package and the MCP Registry entry are prepared, not published.

### Not Built Yet

- [ ] Vector embeddings for semantic search
- [ ] File import/export (JSON, Markdown, CSV)
- [ ] Data encryption for sensitive information
- [ ] Web UI for management
- [ ] Multi-user support
- [ ] Cloud sync

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md), then open a pull request. For a question or a problem that [Troubleshooting](#troubleshooting) does not solve, [open an issue](https://github.com/Sagargupta16/SelfHub/issues). Report a vulnerability as [SECURITY.md](SECURITY.md) says.

## License

MIT, see [LICENSE](LICENSE).

## Acknowledgments

Built with the [Model Context Protocol SDK](https://github.com/modelcontextprotocol/typescript-sdk), [Mongoose](https://mongoosejs.com/), [TypeScript](https://www.typescriptlang.org/) and [pnpm](https://pnpm.io/). More about the clients: [Claude Desktop](https://claude.ai/download), [GitHub Copilot](https://github.com/features/copilot).

---

**Made by [Sagargupta16](https://github.com/Sagargupta16)**

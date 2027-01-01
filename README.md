# ChemLab ELN

[فارسی](README.fa.md)

An electronic lab notebook for chemistry labs that runs inside Telegram, as a Mini App plus a bot. It is free, and its interface is in Persian (right to left).

Lab work is kept as **workspace → project → sample → test run**. Repeating a synthesis or a measurement creates a new record linked to the one it came from, so nothing is overwritten and the history stays readable.

## What it does

- Projects and samples, with automatic sample codes
- Test runs with a form for each test type (validated with JSON Schema), reruns and their lineage
- File upload from the app, or by sending a file to the bot
- QR labels for samples, and scanning them
- Search by sample fields, and an offline cache of data already viewed
- Charts of XRD and FTIR instrument files on the test run page
- Word and PDF reports
- Team workspaces with roles and single-use invite links
- Admin panel: totals, user search and blocking, storage limits and app settings

## State

In development, with no public server yet. It runs locally and is covered by automated tests. The production scripts exist but have not been used on a real server, and the app has not been tried inside a real Telegram client yet.

## Run it locally

You need git, make, Docker with Compose, [uv](https://docs.astral.sh/uv/) and Node.js 26 with pnpm 12. On Windows, use WSL. On Linux x64 or WSL, `bash scripts/setup-node.sh` installs Node.js and pnpm.

```bash
git clone https://github.com/h-shayeg/chemlab.git
cd chemlab
echo 'TELEGRAM_BOT_TOKEN=123456:local-dev-token' > .env
make up
make migrate
make fe-install
make dev-init-data
make fe-dev
```

Then open <http://127.0.0.1:5173>. The made-up token is enough to use the app in a browser, where `make dev-init-data` signs you in as a test user. That sign-in lasts a day; run it again after that. The bot itself needs a real token from [BotFather](https://t.me/BotFather).

`make down` stops everything and keeps the data.

## Tests

```bash
cd backend && uv sync && cd ..
make check
```

This runs the linters, type checks, and the backend and frontend tests. It needs Docker for the test database, and the Pango libraries for PDF reports (on Ubuntu or Debian: `sudo apt-get install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`).

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy, PostgreSQL 16, Redis with ARQ, aiogram 3
- **Frontend:** React, TypeScript, Vite, Tailwind CSS
- **Infrastructure:** Docker Compose, Caddy, and any S3-compatible file store (SeaweedFS is bundled)

## More

- [Installing on a server](docs/DEPLOY.md) (Persian)
- [Architecture](docs/ARCHITECTURE.md) (Persian)
- [Contributing](CONTRIBUTING.md)
- [Reporting a security problem](SECURITY.md)

`docs/history/` holds the original plan and the prompts from the early, AI-assisted development. It is kept as a record and is out of date.

## License

[MIT](LICENSE). The bundled Vazirmatn font is under the [SIL Open Font License](backend/app/modules/reports/fonts/OFL.txt).

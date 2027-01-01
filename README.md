# ChemLab ELN

Telegram Mini App and bot Electronic Lab Notebook (ELN) for chemistry labs.

## Prerequisites
- git, make, uv (Python 3.12+), pre-commit

## Usage
```bash
cd backend && uv sync
cd .. && make check
make patch T=Txx
```

## Production
Server install, updates, backup and restore: [docs/DEPLOY.md](docs/DEPLOY.md).

# Team setup guide

Repository (private): `git@github.com:mencaire/apan5400-term-project.git`

Everyone gets the same Python packages, databases, and Spark version. Budget about 30
minutes, plus time to copy the data.

## 1. Install these once

| Tool | Why | macOS | Windows |
|---|---|---|---|
| WSL 2 (Windows only) | Spark and `make` work properly only in a Linux shell | n/a | `wsl --install` in an admin PowerShell, reboot, then do **every step below inside Ubuntu** |
| Git + make | clone the repo, run project commands | `xcode-select --install` | `sudo apt update && sudo apt install -y git make` |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | runs MongoDB and PostgreSQL | install, open once | install, turn on Settings → Resources → WSL integration → Ubuntu |
| [uv](https://docs.astral.sh/uv/) 0.13 or newer | installs Python 3.12 and the locked packages | `brew install uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Java 17 | needed by Spark (notebook 02) | `brew install openjdk@17`, then `sudo ln -sfn $(brew --prefix)/opt/openjdk@17/libexec/openjdk.jdk /Library/Java/JavaVirtualMachines/openjdk-17.jdk` | `sudo apt install -y openjdk-17-jre-headless` |
| Node.js 22 (exactly; npm refuses other versions) | builds the web page in `web/` | `brew install node@22`, then `echo 'export PATH="$(brew --prefix node@22)/bin:$PATH"' >> ~/.zshrc` and open a new terminal (`node --version` must print v22) | `curl -fsSL https://deb.nodesource.com/setup_22.x \| sudo -E bash -`, then `sudo apt install -y nodejs` |

**Not needed:** Python, MongoDB, PostgreSQL, pip installs, or global npm packages. uv,
Docker and `npm ci` (run by `make setup`) handle them.

## 2. Get access to the repo

1. Accept the GitHub invitation (from the email, or at https://github.com/notifications).
   It expires after 7 days.
2. Let GitHub recognise your laptop over SSH. Skip this if `ssh -T git@github.com`
   already greets you by name.
   ```bash
   ssh-keygen -t ed25519 -C "you@example.com"   # press Enter to accept the defaults
   cat ~/.ssh/id_ed25519.pub                     # copy the printed line
   ```
   On GitHub: **Settings → SSH and GPG keys → New SSH key**, paste the line, save. Then
   run `ssh -T git@github.com` and answer `yes` once.

## 3. Clone and set up

```bash
git clone git@github.com:mencaire/apan5400-term-project.git
cd apan5400-term-project
make setup     # .venv from uv.lock, web/node_modules, kernel "Python (nycstay)", hooks, .env
make up        # MongoDB + PostgreSQL in Docker (first run downloads ~1.6 GB of images)
make doctor    # checks everything; each failed line says how to fix it
```

On a ready machine every line is `OK`. MongoDB shows `WARN ... empty` until notebook 03
has run, which is expected.

## 4. Get the data (not in git)

Download `inside_airbnb.zip` (0.3 GB) and `nyc_311.zip` (2.8 GB, 16.3 GB unzipped) from
the [team Drive folder](https://drive.google.com/drive/folders/1D2O5Dr_J4bjW5INxzdQiNBDm6fd3txh7?usp=sharing)
into `data/raw/`, then unzip them there:

```bash
cd data/raw
unzip inside_airbnb.zip -x '__MACOSX/*'
unzip nyc_311.zip -x '__MACOSX/*'
cd ../..
make doctor    # both raw-data lines should say OK
```

Each zip contains its own folder, so this creates `data/raw/inside_airbnb/nyc/<date>/`
and `data/raw/nyc_311/2026-11-06/`. Needs ~20 GB free. Details, Windows steps, and rules
are in the README section [Get the data](../README.md#get-the-data). Don't download the
sources yourself: a new 311 export has different rows and our numbers would no longer
match.

**App-only shortcut:** one person runs notebooks 01-02 and shares `data/gold/` (a few MB)
on the team drive. Others copy it into their own `data/gold/` and run only notebook 03.
That path needs neither Java nor the 16 GB file.

## 5. Daily use

| Command | What it does |
|---|---|
| `git pull`, then `make setup` | get teammates' changes (re-syncs packages if `uv.lock` or `web/package-lock.json` changed) |
| `make up` / `make down` | start / stop the databases (data is kept) |
| `make lab` | JupyterLab; run notebooks 01 → 04 with kernel "Python (nycstay)" |
| `make serve` | API + built page at http://localhost:8000 (API docs at `/api/docs`) |
| `make web-dev` | the page with live reload at http://localhost:5173 (needs `make serve`) |
| `make web-build` | build the page into `web/dist` so `make serve` shows it |
| `make app` | the whole demo in Docker at http://localhost:8000 |
| `make test`, `make lint` | run before every push |
| `make mongo-shell`, `make psql` | database shells inside the containers |
| `make reset-db` | wipe both databases, then re-run notebook 03 |

Optional GUIs: MongoDB Compass with
`mongodb://nycstay:change-me@localhost:27018/?authSource=admin`; DBeaver or pgAdmin with
host `localhost`, port `5433`, and the user, password, and database from `.env`.

## 6. Team rules

1. Work on a branch (`git switch -c <first-name>/<topic>`), push it, open a pull request
   into `main`, and get one review. CI (lint, tests, web build) must pass before merging.
2. Add Python packages only with `uv add <name>` (dev tools: `uv add --optional dev
   <name>`), and commit `pyproject.toml` and `uv.lock` together. Never `pip install` into
   `.venv`. Web packages: `cd web && npm install <name>`, and commit `web/package.json`
   and `web/package-lock.json` together.
3. Never commit `data/` or `.env` (`.gitignore` already blocks them). Commit hooks strip
   notebook outputs, format code with ruff, and reject files over 5 MB. If a hook changes
   a file, the commit stops: run `git add .` and commit again.
4. Database versions change only in `docker-compose.yml`, announced to the team. Schema
   changes go in a new `sql/00N_*.sql` file that is safe to run twice.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Permission denied (publickey)` on clone | Step 2: add your SSH key; accept the invitation first |
| `Repository not found` | Invitation not accepted yet, or you're signed in to a different GitHub account |
| `Unable to locate a Java Runtime` / Spark `JAVA_GATEWAY_EXITED` | Install Java 17 (step 1), open a new terminal |
| `connection refused` on 5433 / 27018 | Start Docker Desktop, then `make up` |
| `role "nycstay" does not exist` | Another PostgreSQL uses the port: set a free `POSTGRES_PORT` in `.env`, `make up` |
| `password authentication failed` | `.env` changed after the first start: `make reset-db` |
| Spark `OutOfMemoryError` | Set `SPARK_DRIVER_MEMORY=4g` in `.env` on 8 GB laptops |
| Notebook can't import `nycstay` | Choose the kernel "Python (nycstay)" |
| `npm: command not found` / doctor says Node FAIL / `EBADENGINE` | Install Node.js 22 (step 1), open a new terminal, check `node --version` prints v22, then `make setup` |
| doctor says Java WARN (found 21) | Spark still runs, but install Java 17 (step 1) so we all match |
| Page at :8000 says "not built yet" | `make web-build` (or use `make web-dev` on :5173) |
| `make web-dev` shows API errors | `make serve` must be running in another terminal |
| Port 8000 already in use | Set `API_PORT=8001` in `.env` (and `API_URL=http://localhost:8001 npm run dev` for the page) |

## Why the setup is identical for everyone

| Piece | Pinned by |
|---|---|
| Python 3.12 | `.python-version` (uv installs it) |
| Python packages | `uv.lock` (`make setup` runs `uv sync`) |
| uv | `required-version` in `pyproject.toml` (older uv stops with an error) |
| Node.js 22 | `web/.nvmrc` + `engine-strict` in `web/.npmrc` (npm refuses other versions) |
| Web packages | `web/package-lock.json` (`make setup` runs `npm ci`) |
| Java 17 | checked by `make doctor` (and used by CI) |
| The demo app | `docker/api.Dockerfile` (`make app` builds it the same way everywhere) |
| MongoDB 7.0.14, PostgreSQL 16.4 | exact image tags in `docker-compose.yml` |
| Database schema | `sql/001_metadata_schema.sql`, applied automatically |
| Ports and passwords | `.env.example` → your private `.env`. Ports are 5433 / 27018 so they never clash with a database already installed on your laptop. The default password `change-me` only protects your local containers. |

Each teammate's databases live in Docker volumes on their own laptop, so nobody can break
anyone else's data.

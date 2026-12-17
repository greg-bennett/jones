# Jones

A personal workbench for a presales solution architect. Test it with dummy data only; it isn't connected to any employer system.

## Run it

You need Docker Desktop.

```sh
docker compose up -d --build
```

Open http://localhost:8010. It starts with fictional demo data.

- Stop: `docker compose down` (your data is kept)
- Update after pulling changes: `docker compose up -d --build`
- Wipe everything, including data: `docker compose down -v`

## What's in v0.1

- **My day**: overdue, due today, waiting on others, deals with no next step, quick add
- **Projects**: add from the + on My day, edit or delete by clicking the company name on a card
- **Requests**: board (drag between columns) and list views
- Reset to demo data from the settings cog

Next: deal workspace (v0.2), time and reporting (v0.3), content library (v0.4).

## Develop

```sh
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest
uvicorn app.main:app --reload
```

User management is built but switched off: see [docs/users-and-roles.md](docs/users-and-roles.md).

Database changes go in as a new entry at the end of `MIGRATIONS` in `app/db.py`.

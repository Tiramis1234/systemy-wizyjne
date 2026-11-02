# systemy-wizyjne

Machine Vision Systems course project (2026/27): a FastAPI + OpenCV application with a Vue frontend for experimenting with image processing methods and performing a complete product inspection.

## Running

Requirements: [uv](https://docs.astral.sh/uv/), Node.js 22+ (or only Docker).

```bash
# Backend (http://localhost:8000, API docs at /docs)
uv sync
uv run fastapi dev app/main.py

# Frontend (http://localhost:5173), in a second terminal
cd frontend && npm install && npm run dev
```

With Docker (frontend at http://localhost:4173):

```bash
docker compose up --build                                          # without camera
docker compose -f docker-compose.yml -f compose.camera.yaml up --build  # with /dev/video0
```

Tests and lint: `uv run pytest`, `uv run ruff check .`, `cd frontend && npm run test`

P03 comparison table (parameters from `config/`): `uv run python scripts/compare_tone.py`

Stage ZIP: `scripts/make_zip.sh 01` creates `Lenarczyk_Marek_Inf_Projekt01.zip` from the last commit.

## Schedule

Group 1: 11:00–11:45, group 2: 11:55–12:40.

| Meeting | Date       | Scope                    |
|---------|------------|--------------------------|
| 1       | 2026-10-06 | Organization, project charter |
| 2       | 2026-10-13 | P01 |
| 3       | 2026-10-20 | P02 |
| 4       | 2026-10-27 | P03 |
| 5       | 2026-11-03 | P04 |
| 6       | 2026-11-10 | P05 |
| 7       | 2026-11-17 | P06 |
| 8       | 2026-11-24 | P07 |
| 9       | 2026-12-01 | P08 |
| 10      | 2026-12-08 | P09 |
| 11      | 2026-12-15 | P10 |
| 12      | 2026-12-22 | P11 |
| 13      | 2027-01-12 | P12 |
| 14–15   | 2027-01-19, 2027-01-26 | Presentations and defenses |

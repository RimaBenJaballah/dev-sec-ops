# dev-sec-ops: my own DevSecOps lab

A small to-do list REST API (Python + Flask) with a secure CI/CD pipeline on GitHub Actions.
The app is simple on purpose: the lab is about the pipeline.

## API
| Method | URL | What it does |
|---|---|---|
| GET | `/health` | Says the app is alive |
| GET | `/tasks` | Lists all tasks |
| POST | `/tasks` | Adds a task. Body: `{"title": "..."}` |
| GET | `/tasks/<id>` | Shows one task |
| PATCH | `/tasks/<id>/done` | Marks a task as done |
| DELETE | `/tasks/<id>` | Deletes a task |

## Run it locally
```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest --cov=app
gunicorn --bind 127.0.0.1:8000 --no-control-socket app:app
```

## Pipeline (phase 1)
Gitleaks -> tests + coverage -> SonarCloud (Quality Gate) -> Docker build (once) -> Trivy -> smoke test -> push to Docker Hub (main only)

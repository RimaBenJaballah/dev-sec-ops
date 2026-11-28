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

## Pipeline
Gitleaks -> pip-audit -> Bandit -> tests + coverage -> SonarCloud (Quality Gate) -> Hadolint -> Trivy config
-> Docker build (once) -> Trivy image -> smoke test -> ZAP API scan -> reports to the Security tab
-> push to Docker Hub (main only)

## Monitoring (on your PC only)
```bash
cd monitoring
cp .env.example .env        # then put your own Grafana password in .env
docker compose up -d --build
```
- App: http://localhost:8000/health
- Prometheus: http://localhost:9090 (Status -> Targets: todo-api should be UP)
- Grafana: http://localhost:3001 (user admin, password from .env) -> Dashboards -> DevSecOps lab -> To-do API

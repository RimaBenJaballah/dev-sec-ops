# Securing a CI/CD pipeline (DevSecOps project)

[![CI](https://github.com/RimaBenJaballah/dev-sec-ops/actions/workflows/ci.yml/badge.svg)](https://github.com/RimaBenJaballah/dev-sec-ops/actions/workflows/ci.yml)

My DevSecOps project: a GitHub Actions pipeline that checks the code, the libraries, the Docker image and the running app, and only pushes the image to Docker Hub if all of it passes.

The app is a small to-do list API in Python (Flask + Gunicorn). I kept it small on purpose so I could spend my time on the pipeline, not the app.

## Why I built it

In class we built a pipeline for a Java app. It looked secure, but when I went through it step by step, most of the security checks couldn't actually stop anything:

- the Trivy image scan had `exit-code: 0`, so it never failed
- the smoke test ended with `|| echo`, so it could not fail either
- SonarCloud did not wait for the Quality Gate, so bad code still passed
- the image was pushed to Docker Hub even from pull requests
- actions used moving tags (`@master`, `@v2`), and some of those versions were deprecated or vulnerable

So I rebuilt it from scratch with one rule: if a check finds something, the run fails and nothing gets published.

## How the pipeline works

It's one job. I build the Docker image **once**, tag it with the commit SHA, and that exact image is the one that gets scanned, attacked and pushed. No rebuilding between steps.

### Before the pipeline (set up once)

```mermaid
flowchart LR
    T["Docker Hub token<br/>not your password"] --> S["GitHub Secrets<br/>tokens kept safe"]
    P["git push / PR<br/>to main"] --> PP["Push protection<br/>blocks known secrets"]
    PP --> CI(["CI pipeline starts"])

    classDef secret fill:#eef0fb,stroke:#8a8fd6,color:#222
    classDef step fill:#f4f3f0,stroke:#999,color:#222
    class T,S,PP secret
    class P,CI step
```

### The pipeline (`ci.yml`)

Orange boxes are gates: if one of them finds a problem, the run stops there.

```mermaid
flowchart LR
    subgraph S1["1 · Code checks"]
        direction TB
        A1["Checkout<br/>full git history"] --> A2["Gitleaks<br/>secret scan"]
        A2 --> A3["Setup Python 3.14<br/>+ install libs"]
        A3 --> A4["pip-audit<br/>library CVEs"]
        A4 --> A5["Bandit<br/>risky code"]
        A5 --> A6["pytest<br/>18 tests, 100%"]
        A6 --> A7["SonarCloud<br/>Quality Gate"]
    end

    subgraph S2["2 · Container checks"]
        direction TB
        B1["Hadolint<br/>Dockerfile lint"] --> B2["Trivy config<br/>Dockerfile rules"]
        B2 --> B3["Docker build<br/>once, tag :sha"]
        B3 --> B4["Trivy image<br/>fixable HIGH/CRITICAL"]
    end

    subgraph S3["3 · Run and attack"]
        direction TB
        C1["Run container<br/>port 8000"] --> C2["Smoke test<br/>curl --fail /health"]
        C2 --> C3["ZAP API scan<br/>attacks openapi.yaml"]
        C3 --> C4["Stop container<br/>always runs"]
    end

    subgraph S4["4 · Report and publish"]
        direction TB
        D1["Upload SARIF<br/>4 reports, always"] --> SEC[("GitHub<br/>Security tab")]
        D1 --> D2{"Push to<br/>main?"}
        D2 -- yes --> D3["Docker login<br/>token from Secrets"]
        D3 --> D4["Docker push<br/>:sha and :latest"]
        D4 --> HUB[("Docker Hub<br/>todo-api")]
        D2 -- "no (PR)" --> D5["Nothing<br/>published"]
    end

    S1 --> S2 --> S3 --> S4

    classDef step fill:#f4f3f0,stroke:#999,color:#222
    classDef gate fill:#fbece6,stroke:#d9825b,color:#222
    classDef secret fill:#eef0fb,stroke:#8a8fd6,color:#222
    classDef out fill:#e8f5ee,stroke:#5aa77b,color:#222
    class A1,A3,B3,C1,C4,D2,D5 step
    class A2,A4,A5,A6,A7,B1,B2,B4,C2,C3 gate
    class D3 secret
    class D1,D4,SEC,HUB out
    style S1 fill:#ffffff,stroke:#bbb,color:#222
    style S2 fill:#ffffff,stroke:#bbb,color:#222
    style S3 fill:#ffffff,stroke:#bbb,color:#222
    style S4 fill:#ffffff,stroke:#bbb,color:#222
```

| Stage | Step | Tool | What it catches |
|---|---|---|---|
| 1. Code | Secrets | **Gitleaks** | Passwords, API keys and tokens committed to Git |
| | Dependencies (SCA) | **pip-audit** | Python libraries with known vulnerabilities (CVEs) |
| | Code (SAST) | **Bandit** | Risky Python code, like debug mode on, `eval`, weak crypto |
| | Tests | **pytest + coverage** | Broken behavior. 18 tests, 100% coverage |
| | Code quality | **SonarCloud** | Bugs, code smells, security hotspots. Fails if the Quality Gate fails |
| 2. Container | Dockerfile habits | **Hadolint** | Bad Dockerfile practices (unpinned packages, running as root...) |
| | Dockerfile security | **Trivy config** | Misconfigurations like a missing `HEALTHCHECK` or root user |
| | Image | **Trivy image** | HIGH and CRITICAL CVEs in the OS packages and libraries of the final image |
| 3. Run | Smoke test | **curl --fail** | The container starts but the app does not answer |
| | Attack (DAST) | **OWASP ZAP API scan** | Problems only visible on a running app: missing security headers, error pages that leak details. ZAP reads `openapi.yaml` to know which URLs to attack |
| 4. Publish | Push | **Docker Hub** | Only on a push to `main`, only after every check above passed. Tags: `:sha` and `:latest` |

The Bandit, Hadolint and Trivy reports are uploaded in SARIF format, so the findings show up in the repo's **Security** tab. The ZAP report is saved as a run artifact.

## Other things I locked down

| Area | What I did |
|---|---|
| Supply chain | Every action is pinned to a full commit SHA, not a tag. Dependabot updates pip packages, actions and the Docker base image every week |
| Permissions | The workflow token is read-only by default. The job only gets `security-events: write` to upload reports |
| Secrets | Docker Hub and SonarCloud tokens live in GitHub Secrets. GitHub push protection is on |
| Docker image | `python:3.14-slim`, OS security updates applied, pip removed after install, runs as a non-root user (UID 10001), `HEALTHCHECK` on `/health` |
| Build context | `.dockerignore` sends only `app.py` and `requirements.txt` to the build. `.gitignore` blocks `.env` and reports |
| App | Debug off, input checks, JSON errors (no HTML error pages), 8 security headers on every response (CSP, X-Frame-Options, CORP, COOP, COEP...) |
| Dependencies | Every library pinned to an exact version |

## What the checks caught while I was building it

The pipeline failed on me several times. Each time I fixed the cause instead of turning the check off:

| Tool | Finding | Fix |
|---|---|---|
| Trivy image | HIGH CVEs in `zstd` (base image) and in old libraries bundled inside pip | Apply Debian updates, remove pip from the image ([36fb7ad](https://github.com/RimaBenJaballah/dev-sec-ops/commit/36fb7ad)) |
| Hadolint | `USER` set by name, so tools can't verify it is not root | Switch to the numeric UID 10001 ([0859da2](https://github.com/RimaBenJaballah/dev-sec-ops/commit/0859da2)) |
| Trivy config | No `HEALTHCHECK` in the Dockerfile | Added one using Python, no extra tool needed ([a581d6b](https://github.com/RimaBenJaballah/dev-sec-ops/commit/a581d6b)) |
| ZAP | Missing Content-Security-Policy, HTML error pages | Security headers + JSON error handler ([5d83b1a](https://github.com/RimaBenJaballah/dev-sec-ops/commit/5d83b1a)) |
| ZAP | Missing Cross-Origin-Resource-Policy | Added the cross-origin isolation headers ([ddb34ac](https://github.com/RimaBenJaballah/dev-sec-ops/commit/ddb34ac)) |

## The API

| Method | URL | What it does |
|---|---|---|
| GET | `/health` | Says the app is alive |
| GET | `/tasks` | Lists all tasks |
| POST | `/tasks` | Adds a task. Body: `{"title": "..."}` |
| GET | `/tasks/<id>` | Shows one task |
| PATCH | `/tasks/<id>/done` | Marks a task as done |
| DELETE | `/tasks/<id>` | Deletes a task |
| GET | `/metrics` | Metrics for Prometheus |

## Run it locally

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest --cov=app
gunicorn --bind 127.0.0.1:8000 --no-control-socket app:app
```

Or with Docker:

```bash
docker build -t todo-api .
docker run -p 127.0.0.1:8000:8000 todo-api
curl http://localhost:8000/health
```

## Run the pipeline

The pipeline runs on every push and pull request to `main`. You can also start it by hand: **Actions > CI > Run workflow**.

To run it in your own fork, add these repository secrets:

| Secret | Used for |
|---|---|
| `SONAR_TOKEN` | SonarCloud analysis (also turn off Automatic Analysis in SonarCloud) |
| `DOCKERHUB_USERNAME` | Docker Hub account name |
| `DOCKERHUB_TOKEN` | Docker Hub access token (not your password) |

## Monitoring (local only)

This part runs on my PC only, not in the pipeline. Prometheus reads the app's `/metrics` every 15 seconds and Grafana shows them on a dashboard that loads by itself. Ports are bound to `127.0.0.1`, the images are pinned to exact versions, and the Grafana password is in `.env`, which Git ignores.

```mermaid
flowchart LR
    APP["To-do API<br/>127.0.0.1:8000"] -- "/metrics every 15s" --> PR["Prometheus<br/>127.0.0.1:9090"]
    PR --> GR["Grafana<br/>127.0.0.1:3001, password in .env"]
    GR --> DB["To-do API dashboard<br/>auto-loaded"]

    classDef step fill:#f4f3f0,stroke:#999,color:#222
    classDef secret fill:#eef0fb,stroke:#8a8fd6,color:#222
    class APP,PR,DB step
    class GR secret
```

```bash
cd monitoring
cp .env.example .env        # then set your own Grafana password in .env
docker compose up -d --build
```

- App: http://localhost:8000/health
- Prometheus: http://localhost:9090 (Status > Targets: `todo-api` should be UP)
- Grafana: http://localhost:3001 (user `admin`, password from `.env`) > Dashboards > DevSecOps lab > To-do API

## Project structure

```
.github/workflows/ci.yml   the pipeline
.github/dependabot.yml     weekly updates for pip, actions, Docker
app.py                     the API
tests/                     pytest tests
openapi.yaml               API description used by ZAP
Dockerfile                 hardened image
sonar-project.properties   SonarCloud settings
monitoring/                Prometheus + Grafana (docker compose)
```

"""Small to-do list REST API used for the DevSecOps lab."""

from itertools import count
from threading import Lock

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from prometheus_client import CollectorRegistry
from prometheus_flask_exporter import PrometheusMetrics

# Security headers added to EVERY answer (S18). They tell the browser:
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",  # trust our Content-Type, don't guess
    "X-Frame-Options": "DENY",  # never show us inside another site
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; form-action 'none'",  # load nothing
    "Referrer-Policy": "no-referrer",  # don't leak our URLs to other sites
    "Cache-Control": "no-store",  # don't keep copies of our data
    "Cross-Origin-Resource-Policy": "same-origin",  # other sites can't load our answers
    "Cross-Origin-Opener-Policy": "same-origin",  # isolate us from other windows
    "Cross-Origin-Embedder-Policy": "require-corp",  # isolate us from other sites' files
}


def create_app():
    app = Flask(__name__)

    # Monitoring (S19): adds /metrics for Prometheus (request counts, response times).
    # Each app gets its own registry, so tests can create many apps.
    PrometheusMetrics(app, registry=CollectorRegistry())

    # Errors Flask creates itself (unknown URL, wrong method...) answer in JSON too,
    # not in HTML: an API should always answer in the same format.
    @app.errorhandler(HTTPException)
    def json_error(error):
        return jsonify(error=error.name.lower()), error.code

    @app.after_request
    def add_security_headers(response):
        response.headers.update(SECURITY_HEADERS)
        return response

    # Tasks live in memory: simple on purpose, the lab is about the pipeline.
    tasks = {}
    next_id = count(1)
    lock = Lock()

    def read_title():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return None
        title = data.get("title")
        if not isinstance(title, str) or not title.strip():
            return None
        return title.strip()

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/tasks")
    def list_tasks():
        return jsonify(list(tasks.values()))

    @app.post("/tasks")
    def add_task():
        title = read_title()
        if title is None:
            return jsonify(error="title is required"), 400
        with lock:
            task = {"id": next(next_id), "title": title, "done": False}
            tasks[task["id"]] = task
        return jsonify(task), 201

    @app.get("/tasks/<int:task_id>")
    def get_task(task_id):
        task = tasks.get(task_id)
        if task is None:
            return jsonify(error="task not found"), 404
        return jsonify(task)

    @app.patch("/tasks/<int:task_id>/done")
    def mark_done(task_id):
        task = tasks.get(task_id)
        if task is None:
            return jsonify(error="task not found"), 404
        task["done"] = True
        return jsonify(task)

    @app.delete("/tasks/<int:task_id>")
    def delete_task(task_id):
        with lock:
            task = tasks.pop(task_id, None)
        if task is None:
            return jsonify(error="task not found"), 404
        return app.response_class(status=204, mimetype="application/json")

    return app


app = create_app()

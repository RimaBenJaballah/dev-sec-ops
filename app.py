"""Small to-do list REST API used for the DevSecOps lab."""

from itertools import count
from threading import Lock

from flask import Flask, jsonify, request


def create_app():
    app = Flask(__name__)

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
        return "", 204

    return app


app = create_app()

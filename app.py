"""A small, persistent task management REST API and dashboard."""
import os
import sqlite3
import tempfile
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request, url_for
from werkzeug.exceptions import HTTPException

STATUSES = ("pending", "in_progress", "completed")
MAX_TITLE_LENGTH = 200
SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 200),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending', 'in_progress', 'completed'))
);
"""


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    database = (Path(tempfile.gettempdir()) / "tasks.sqlite"
                if os.environ.get("VERCEL") == "1"
                else Path(app.instance_path) / "tasks.sqlite")
    app.config.from_mapping(DATABASE=str(database),
                            MAX_CONTENT_LENGTH=64 * 1024)
    if test_config:
        app.config.update(test_config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"], timeout=5)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    with app.app_context():
        db().executescript(SCHEMA)
        db().commit()

    def error(message, code):
        return jsonify(error=message), code

    def json_object():
        if not request.is_json:
            return None, error("Content-Type must be application/json", 415)
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return None, error("Request body must be a valid JSON object", 400)
        return data, None

    @app.errorhandler(HTTPException)
    def http_error(exc):
        # Keep headers such as Allow on 405 while returning JSON.
        response = exc.get_response()
        response.set_data(app.json.dumps({"error": exc.description}))
        response.content_type = "application/json"
        return response

    @app.get("/")
    def dashboard():
        return render_template("index.html")

    @app.post("/tasks")
    def create_task():
        data, failure = json_object()
        if failure:
            return failure
        if set(data) - {"title"}:
            return error("Only the title field is accepted", 400)
        title = data.get("title")
        if not isinstance(title, str) or not title.strip():
            return error("Title must be a non-empty string", 400)
        title = title.strip()
        if len(title) > MAX_TITLE_LENGTH:
            return error("Title must be at most 200 characters", 400)
        if any(0xD800 <= ord(ch) <= 0xDFFF or ch == "\x00" for ch in title):
            return error("Title contains invalid characters", 400)

        connection = db()
        with connection:
            cursor = connection.execute(
                "INSERT INTO tasks (title) VALUES (?)", (title,)
            )
        task = {"id": cursor.lastrowid, "title": title, "status": "pending"}
        response = jsonify(task)
        response.status_code = 201
        response.headers["Location"] = url_for("get_task", task_id=task["id"])
        return response

    @app.get("/tasks")
    def list_tasks():
        status = request.args.get("status")
        if status is not None and status not in STATUSES:
            return error("Invalid status filter", 400)
        if status is None:
            rows = db().execute("SELECT * FROM tasks ORDER BY id").fetchall()
        else:
            rows = db().execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY id", (status,)
            ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.get("/tasks/<int:task_id>")
    def get_task(task_id):
        if not 0 < task_id <= 2**63 - 1:
            return error("Task not found", 404)
        row = db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            return error("Task not found", 404)
        return jsonify(dict(row))

    @app.patch("/tasks/<int:task_id>")
    def update_status(task_id):
        if not 0 < task_id <= 2**63 - 1:
            return error("Task not found", 404)
        data, failure = json_object()
        if failure:
            return failure
        if set(data) != {"status"}:
            return error("Provide only the status field", 400)
        status = data["status"]
        if not isinstance(status, str) or status not in STATUSES:
            return error("Status must be pending, in_progress or completed", 400)

        connection = db()
        with connection:
            cursor = connection.execute(
                "UPDATE tasks SET status = ? WHERE id = ?", (status, task_id)
            )
            if cursor.rowcount == 0:
                return error("Task not found", 404)
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return jsonify(dict(row))

    @app.delete("/tasks/<int:task_id>")
    def delete_task(task_id):
        if not 0 < task_id <= 2**63 - 1:
            return error("Task not found", 404)
        connection = db()
        with connection:
            cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            if cursor.rowcount == 0:
                return error("Task not found", 404)
        return "", 204

    return app


app = create_app()


if __name__ == "__main__":
    app.run()

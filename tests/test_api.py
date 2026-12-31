"""Isolated, synthetic integration tests for the Flask API."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import app as vercel_app, create_app


class TaskAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = {"TESTING": True, "DATABASE": str(Path(self.temp.name) / "test.sqlite")}
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def create(self, title="Synthetic task"):
        response = self.client.post("/tasks", json={"title": title})
        self.assertEqual(response.status_code, 201)
        return response.get_json()

    def test_dashboard(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Taskboard", response.data)

    def test_exported_wsgi_entrypoint(self):
        client = vercel_app.test_client()
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        static_response = client.get("/static/app.js")
        try:
            self.assertEqual(static_response.status_code, 200)
        finally:
            static_response.close()

    def test_vercel_uses_temporary_database_path(self):
        with patch.dict("os.environ", {"VERCEL": "1"}):
            with patch("app.tempfile.gettempdir", return_value=self.temp.name):
                deployed_app = create_app()
        self.assertEqual(
            deployed_app.config["DATABASE"],
            str(Path(self.temp.name) / "tasks.sqlite"),
        )

    def test_create_and_location(self):
        response = self.client.post("/tasks", json={"title": "Review notes"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json, {"id": 1, "title": "Review notes", "status": "pending"})
        self.assertEqual(response.headers["Location"], "/tasks/1")
        self.assertEqual(self.client.get(response.headers["Location"]).json, response.json)

    def test_missing_title(self):
        self.assertEqual(self.client.post("/tasks", json={}).status_code, 400)
        self.assertEqual(self.client.get("/tasks").json, [])

    def test_invalid_titles(self):
        for title in ("", "   ", None, 123, [], {}, True, "a" * 201, "a\x00b", "\ud800"):
            with self.subTest(title=repr(title)):
                self.assertEqual(self.client.post("/tasks", json={"title": title}).status_code, 400)
        self.assertEqual(self.client.get("/tasks").json, [])

    def test_title_trim_and_boundary(self):
        self.assertEqual(self.create("  Review notes  ")["title"], "Review notes")
        self.assertEqual(len(self.create("a" * 200)["title"]), 200)

    def test_unicode_title(self):
        self.assertEqual(self.create("తెలుగు 😀")["title"], "తెలుగు 😀")

    def test_forbidden_create_fields(self):
        for body in ({"title": "X", "id": 20}, {"title": "X", "status": "completed"}):
            self.assertEqual(self.client.post("/tasks", json=body).status_code, 400)

    def test_malformed_json(self):
        response = self.client.post("/tasks", data="{bad", content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_nonobject_json(self):
        for raw in ("null", "[]", '"hello"', "42"):
            self.assertEqual(self.client.post("/tasks", data=raw, content_type="application/json").status_code, 400)

    def test_unsupported_content_type(self):
        self.assertEqual(self.client.post("/tasks", data="title=demo").status_code, 415)

    def test_oversized_payload(self):
        response = self.client.post("/tasks", json={"title": "a" * 70000})
        self.assertEqual(response.status_code, 413)

    def test_empty_list(self):
        response = self.client.get("/tasks")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, [])

    def test_list_multiple_and_order(self):
        first = self.create("First")
        second = self.create("Second")
        self.assertEqual(self.client.get("/tasks").json, [first, second])

    def test_duplicate_titles_unique_ids(self):
        self.assertNotEqual(self.create("Same")["id"], self.create("Same")["id"])

    def test_valid_status_updates(self):
        task = self.create()
        path = f"/tasks/{task['id']}"
        for status in ("in_progress", "completed", "pending", "pending"):
            response = self.client.patch(path, json={"status": status})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["status"], status)
            self.assertEqual(response.json["title"], task["title"])
            self.assertEqual(self.client.get(path).json["status"], status)

    def test_invalid_status_no_change(self):
        task = self.create()
        path = f"/tasks/{task['id']}"
        for body in ({"status": "done"}, {"status": None}, {"status": []}, {"status": 1}, {}, {"status": "completed", "title": "X"}):
            self.assertEqual(self.client.patch(path, json=body).status_code, 400)
        self.assertEqual(self.client.get(path).json, task)

    def test_invalid_patch_body(self):
        self.create()
        self.assertEqual(self.client.patch("/tasks/1", data="bad", content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch("/tasks/1", data="status=pending").status_code, 415)

    def test_status_filter(self):
        first = self.create("First")
        second = self.create("Second")
        self.client.patch(f"/tasks/{second['id']}", json={"status": "completed"})
        self.assertEqual(self.client.get("/tasks?status=pending").json, [first])
        self.assertEqual(len(self.client.get("/tasks?status=completed").json), 1)
        self.assertEqual(self.client.get("/tasks?status=unknown").status_code, 400)

    def test_unknown_numeric_id(self):
        self.assertEqual(self.client.get("/tasks/999").status_code, 404)
        self.assertEqual(self.client.patch("/tasks/999", json={"status": "completed"}).status_code, 404)
        self.assertEqual(self.client.delete("/tasks/999").status_code, 404)

    def test_invalid_ids(self):
        for identifier in ("0", "-1", "abc", "1.5", "9223372036854775808"):
            with self.subTest(identifier=identifier):
                path = "/tasks/" + identifier
                self.assertEqual(self.client.get(path).status_code, 404)
                self.assertEqual(self.client.patch(path, json={"status": "completed"}).status_code, 404)
                self.assertEqual(self.client.delete(path).status_code, 404)

    def test_delete_and_list(self):
        task = self.create()
        response = self.client.delete(f"/tasks/{task['id']}")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.data, b"")
        self.assertEqual(self.client.get("/tasks").json, [])
        self.assertEqual(self.client.get("/tasks/1").status_code, 404)

    def test_repeated_deletion_and_id_nonreuse(self):
        self.create()
        self.assertEqual(self.client.delete("/tasks/1").status_code, 204)
        self.assertEqual(self.client.delete("/tasks/1").status_code, 404)
        self.assertEqual(self.create()["id"], 2)

    def test_persistence_across_app_instances(self):
        task = self.create()
        self.client.patch(f"/tasks/{task['id']}", json={"status": "completed"})
        restarted = create_app(self.config).test_client()
        self.assertEqual(restarted.get("/tasks/1").json["status"], "completed")

    def test_sql_like_text_stored_as_data(self):
        title = "'); DROP TABLE tasks; --"
        self.assertEqual(self.create(title)["title"], title)
        self.assertEqual(len(self.client.get("/tasks").json), 1)

    def test_html_like_text_preserved_in_json(self):
        title = "<script>alert(1)</script>"
        self.assertEqual(self.create(title)["title"], title)

    def test_unsupported_method(self):
        response = self.client.put("/tasks")
        self.assertEqual(response.status_code, 405)
        self.assertIn("GET", response.headers["Allow"])
        self.assertIn("error", response.json)


if __name__ == "__main__":
    unittest.main()

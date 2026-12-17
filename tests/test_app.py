import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app import main, research, savant


class SimulationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        main._jobs.clear()
        main._starts.clear()
        self.client = TestClient(main.app)
        self.request = {"deviation": "What if the letter arrived?"}

    def test_play_and_citations(self):
        story = main.load_story()
        self.assertEqual(len(story["by_id"]), 24)
        self.assertIn("two and forty hours", story["by_id"]["A4S1"].text.lower())
        data = self.client.get("/api/demo").json()
        data["ripples"][0]["scene_id"] = "A9S1"
        data["ripples"][0]["evidence_scene_ids"].append("A9S2")
        checked = main.validate_result(data, set(story["by_id"]))
        self.assertEqual(checked["_validation"]["invalid_citations"], ["A9S1", "A9S2"])

    async def test_schema_fallback(self):
        post = AsyncMock(side_effect=[
            httpx.Response(400),
            httpx.Response(200, json={"choices": [{"message": {"content": '{"title":"Test"}'}}]}),
        ])
        with patch.object(savant, "api_key", return_value="test"), patch.object(httpx.AsyncClient, "post", post):
            result = await savant.simulate("play", "question", None, "title")
        self.assertEqual(result["title"], "Test")
        self.assertEqual(post.await_count, 2)
        self.assertNotIn("response_format", post.call_args.kwargs["json"])

    async def test_research_uses_articles_without_play(self):
        async def fetch(client, title, limit):
            return title, "Document about " + title

        response = {"_meta": {}, "split": {"scene_id": "S1"},
                    "ripples": [{"scene_id": "S2", "evidence_scene_ids": ["S3"]}]}
        request = main.SimulateRequest(mode="research", deviation="What if Earth had no Moon?")
        main._jobs["test"] = main.Job()
        with patch.object(research, "plan", return_value=["Earth", "Moon", "Tide"]), \
                patch.object(research, "article", fetch), \
                patch.object(savant, "simulate", return_value=response) as simulate:
            await main._generate("test", request, {})
        self.assertIn("[S3] Tide", simulate.call_args.args[0])
        self.assertNotIn("Romeo", simulate.call_args.args[0])
        self.assertTrue(simulate.call_args.kwargs["research"])
        self.assertEqual(main._jobs["test"].result["_sources"]["S2"]["url"], "https://en.wikipedia.org/wiki/Moon")

    async def test_research_rejects_duplicate_or_missing_sources(self):
        with patch.object(research, "plan", return_value=["Moon", "Luna", "Missing"]), \
                patch.object(research, "article", side_effect=[("Moon", "text"), ("Moon", "text"), None]), \
                patch.object(savant, "simulate") as simulate:
            with self.assertRaises(research.InsufficientSources):
                await research.run("What if Earth had no Moon?")
            simulate.assert_not_awaited()

    def test_research_rejects_script_hint(self):
        self.assertEqual(self.client.post("/api/simulate", json={
            **self.request, "mode": "research", "split_scene": "A1S1"}).status_code, 422)

    async def test_busy_poll_result_and_demo_privacy(self):
        demo = main.CACHE_FILE.read_bytes()
        gate = asyncio.Event()

        async def slow(*args):
            await gate.wait()
            return json.loads(demo)

        with patch.object(savant, "simulate", slow):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as c:
                start = await c.post("/api/simulate", json=self.request)
                self.assertEqual(start.status_code, 202)
                key = start.json()["job_id"]
                url = f"/api/simulate/{key}"
                self.assertEqual((await c.get(url)).status_code, 202)
                self.assertEqual((await c.post("/api/simulate", json=self.request)).status_code, 429)
                gate.set()
                await main._jobs[key].task
                self.assertEqual((await c.get(url)).json()["_request"]["deviation"], self.request["deviation"])
                self.assertEqual(main.CACHE_FILE.read_bytes(), demo)
                main._jobs[key].expires = 0
                self.assertEqual((await c.get(url)).status_code, 404)

    async def test_timeout_releases_slot(self):
        async def hang(*args):
            await asyncio.Event().wait()

        with patch.object(savant, "simulate", hang), patch.object(main, "JOB_TIMEOUT", 0.01):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as c:
                for _ in range(2):
                    start = await c.post("/api/simulate", json=self.request)
                    self.assertEqual(start.status_code, 202)
                    key = start.json()["job_id"]
                    await asyncio.wait_for(main._jobs[key].task, 1)
                    self.assertEqual((await c.get(f"/api/simulate/{key}")).status_code, 502)

    def test_failure_redaction_and_rate_limit(self):
        with self.client as c, patch.object(savant, "simulate", side_effect=RuntimeError("private detail")):
            for _ in range(3):
                key = c.post("/api/simulate", json=self.request).json()["job_id"]
                failure = c.get(f"/api/simulate/{key}")
                self.assertEqual(failure.status_code, 502)
                self.assertNotIn("private detail", failure.text)
            limited = c.post("/api/simulate", json=self.request)
            self.assertEqual(limited.status_code, 429)
            self.assertIn("retry-after", limited.headers)

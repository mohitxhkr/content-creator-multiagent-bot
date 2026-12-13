"""Exercise the production media pipeline without publishing or cloud credentials."""
import json
from datetime import date
import os
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from src.yt_studio import config, story_engine, team_runner, viral_scout


class PipelineRenderTest(unittest.TestCase):
    def test_cloud_partial_success_sets_lock_and_fails_job(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        output = root / "outputs"
        report = {"social_manifests": {"youtube": {"uploaded": True}, "facebook": {"error": "rejected"}}}
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "GITHUB_OUTPUT": str(output),
                                     "GITHUB_STEP_SUMMARY": str(root / "summary")}), \
                patch("sys.argv", ["runner", "--publish", "scheduled"]), \
                patch.object(team_runner, "run_production_pipeline", return_value=report), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(SystemExit, "facebook: rejected"):
                team_runner.main()
        self.assertEqual(output.read_text().strip(), "uploaded=true")

    def test_existing_episode_preview_never_switches_to_scheduled(self):
        with patch("sys.argv", ["runner", "--publish-dir", "episode", "--publish", "dry-run"]), \
                patch.object(team_runner, "publish_episode_dir", return_value={}) as publish, redirect_stdout(StringIO()):
            team_runner.main()
        self.assertEqual(publish.call_args.kwargs["mode"], "dry-run")

    def test_invalid_model_draft_uses_complete_offline_story(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(story_engine, "ROOT_DIR", root))
        incomplete = {"beats": [{"vo": "शब्द " * 12}] * 12}
        with patch.object(story_engine, "_gemini_story", return_value=incomplete):
            package = story_engine.generate_story_package(fmt="short", topic="test", seed=7)
        self.assertTrue(package["id"])
        self.assertTrue(package["topic"])
        self.assertTrue(package["winning_package"]["title"])

    def test_short_to_three_preview_manifests(self):
        self._render_preview()

    def test_dated_short_uses_planner_through_render_and_distribution(self):
        plan = team_runner.scheduled_story("2026-12-13")
        with patch.object(team_runner, "scheduled_story", return_value=plan), \
                patch.object(story_engine, "_gemini_story", side_effect=AssertionError("unexpected rewrite")):
            self._render_preview(plan)

    def test_zombie_mela_opener(self):
        with patch.object(team_runner.editorial, "local_day", return_value=date(2026, 12, 15)):
            self._render_preview(team_runner.scheduled_story("2026-12-15"))

    def _render_preview(self, plan=None):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config, "ROOT_DIR", root))
        self.enterContext(patch.object(story_engine, "ROOT_DIR", root))
        cfg = config.load_config()
        cfg["production"]["short_resolution"] = [270, 480]
        self.enterContext(patch.object(team_runner, "load_config", return_value=cfg))
        self.enterContext(patch.dict(os.environ, {"YT_VISUAL_BACKEND": "procedural", "META_ACCESS_TOKEN": ""}))
        self.enterContext(patch.object(viral_scout, "_ytdlp_search", return_value=[]))
        http = self.enterContext(patch("requests.sessions.Session.request", side_effect=AssertionError("unexpected HTTP")))
        ffmpeg = config.get_ffmpeg_exe()
        audio = root / "test.wav"
        subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=12",
                        str(audio)], check=True)
        report = team_runner.run_production_pipeline(
            fmt="short", run_scout=True, use_llm=bool(plan), series_id=None if plan else "haunted-lighthouse-cyclone-shift",
            override_audio=audio, publish_mode="dry-run", platforms=["youtube", "instagram", "facebook"],
        )
        if plan:
            self.assertIsNone(report["viral_scout_summary"])
            self.assertEqual(report["story_id"], plan["id"])
            self.assertEqual(report["seo"]["title"], plan["title"])
            self.assertEqual(report["episode_badge"], "PART 1" if plan.get("arc") else None)
        else:
            self.assertEqual(report["viral_scout_summary"]["collected"], 0)
        self.assertFalse((root / "output" / "series").exists())
        folder = Path(report["work_dir"])
        story = json.loads((folder / "story_package.json").read_text(encoding="utf-8"))
        cues = team_runner.load_srt(report["srt_path"])
        self.assertEqual(len(story["beats"]), len(cues))
        if story["id"] == "zombie-platform":
            hook = "Behen ke paas sirf 40 second the. Mic chhodta, toh zombies uski taraf laut aate."
            self.assertEqual(report["seo"]["title"], "Aakhri Train Sirf 40 Second Rukegi | Zombie Survival")
            self.assertEqual(report["seo"]["thumbnail_text"], "PEELA SWEATER")
            self.assertEqual(story["winning_hook"]["hook"], hook)
            self.assertEqual(" ".join(b["subtitle"] for b in story["beats"][:2]), hook)
            self.assertEqual([cue[2] for cue in cues[:2]], [
                "बहन के पास सिर्फ़ चालीस सेकंड थे।",
                "माइक छोड़ता, तो ज़ॉम्बी उसकी तरफ़ लौट आते।",
            ])
        self.assertEqual(len(report["top_two_hooks"]), 2)
        self.assertEqual(len(report["top_three_titles"]), 3)
        with Image.open(report["thumbnail_path"]) as image:
            self.assertEqual(image.size, (1280, 720))
            image.verify()
        for video in (report["video_path"], report["reel_video_path"]):
            subprocess.run([ffmpeg, "-v", "error", "-xerror", "-i", video, "-map", "0:v:0",
                            "-map", "0:a:0", "-f", "null", "-"], check=True)
        manifests = report["social_manifests"]
        self.assertEqual(set(manifests), {"youtube", "instagram", "facebook"})
        for manifest in manifests.values():
            self.assertEqual(manifest["mode"], "dry-run")
            self.assertFalse(manifest["uploaded"])
            self.assertFalse(manifest.get("queued"))
        status = manifests["youtube"]["status"]
        self.assertEqual(status["privacyStatus"], "private")
        self.assertEqual(status["publishAt"], report["best_schedule"]["publish_at_utc"])
        http.assert_not_called()

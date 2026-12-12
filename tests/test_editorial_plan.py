"""Regressions for dated releases, preflight and viewer-requested finales."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.yt_studio import config, story_engine, team_runner, weekly_planner, youtube_api
from src.yt_studio.monetization_guard import audit_monetization_compliance
from src.yt_studio.sequels import requests_part_two, viewer_requests


class EditorialTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config, "ROOT_DIR", self.root))
        self.enterContext(patch.object(story_engine, "ROOT_DIR", self.root))
        self.enterContext(patch.dict(os.environ, {"GITHUB_RUN_ID": "test", "GITHUB_RUN_ATTEMPT": "1"}))

    def test_devanagari_word_boundaries(self):
        def flags(line):
            return audit_monetization_compliance({"beats": [{"vo": line}]}, {})["early_30s_ad_flags"]
        self.assertEqual(flags("कमरे में कैमरे पर तुम्हारे नाम की पर्ची दिखी।"), [])
        self.assertIn("मरे", flags("वे मरे हुए थे।"))
        self.assertIn("मरे", flags("मरे।"))
        self.assertIn("खून", flags("खून!"))
        self.assertIn("dead", flags("DEAD."))

    def test_dated_schedule_beats_old_questions_and_renders_clean_scripts(self):
        analytics = config.ensure_dirs()["analytics_dir"]
        (analytics / "channel_insights.json").write_text(json.dumps({"top_viewer_questions": ["Part 2?"]}))
        now = datetime(2026, 12, 12, 18, 0, tzinfo=timezone.utc)
        calendar = weekly_planner.build_weekly_calendar(start_utc=now)["calendar"]
        entries = [row for row in calendar["schedule"] if row["format"] == "short"]
        self.assertEqual(len(entries), 7)
        self.assertEqual(entries[0]["story_id"], "forest-bells")
        self.assertEqual(entries[-1]["story_id"], "zombie-wedding-band")
        self.assertEqual(entries[0]["publish_at_local"][11:16], "23:59")
        self.assertEqual(entries[0]["facebook_slot_ist"], "23:59")
        self.assertEqual(entries[1]["publish_at_local"][11:16], "21:30")
        self.assertEqual(entries[1]["facebook_slot_ist"], "21:00")
        self.assertIsNone(weekly_planner.scheduled_story("2026-12-19"))
        for row in entries:
            plan = weekly_planner.scheduled_story(row["date"])
            pkg = story_engine.generate_story_package(planned=plan)
            self.assertEqual(row["story_id"], pkg["id"])
            self.assertIsNone(pkg["episode_badge"])
            seo = team_runner._build_seo_package(pkg, None)
            self.assertEqual(row["title_angle"], seo["title"])
            self.assertNotIn("#part", seo["description"].lower())
            self.assertEqual(audit_monetization_compliance(pkg, seo)["full_script_ad_flags"], [])
        self.assertFalse((self.root / "output" / "series").exists())

    def test_request_language(self):
        for text in ("part 2 please", "Bhai part2 kab aayega?", "पार्ट २ बनाओ", "दूसरा भाग चाहिए", "next part pls", "Part 2?"):
            self.assertTrue(requests_part_two(text), text)
        for text in ("nice", "next", "aage kya hua?", "Part 2 mat banao", "part 2 nahi chahiye",
                     "पार्ट 2 नहीं चाहिए", "part 2 was boring", "part 3 please", "I want part 20",
                     "I don’t want a part 2", "पार्ट २ मत लाओ", "Please stop making part two"):
            self.assertFalse(requests_part_two(text), text)

    def test_top_level_request_must_be_from_identifiable_viewer(self):
        def thread(author):
            return {"snippet": {"topLevelComment": {
                "id": f"c-{author}", "snippet": {"authorChannelId": {"value": author}, "textDisplay": "Part 2 please"},
            }}}
        with patch.object(youtube_api, "get_youtube_service") as service:
            yt = service.return_value
            yt.channels.return_value.list.return_value.execute.return_value = {"items": [{"id": "owner"}]}
            yt.commentThreads.return_value.list.return_value.execute.return_value = {
                "items": [thread("fan"), thread("owner"), thread("")],
            }
            comments = youtube_api.fetch_channel_comment_threads(["vid"], max_per_video=100)
        self.assertEqual([c["is_viewer"] for c in comments], [True, False, False])
        self.assertEqual(viewer_requests([{"id": "vid", "views": "1000"}], comments),
                         [{"video_id": "vid", "views": 1000, "comment_id": "c-fan"}])
        self.assertEqual(viewer_requests([{"id": "vid", "views": "unknown"}], comments), [])

    def test_exact_video_viewer_and_threshold_then_stop(self):
        first = story_engine.generate_story_package(series_id="hospital-ward-minus-two", use_llm=False)
        first["youtube_video_id"] = "vid"
        sid = first["series_id"]
        story_engine.save_series_state(sid, first, first)
        analytics = config.ensure_dirs()["analytics_dir"] / "channel_insights.json"

        def check(views=1000, viewer=True, video="vid", attempt="1"):
            comments = [{"video_id": video, "comment_id": "c", "is_viewer": viewer, "text": "Part 2 please"}]
            videos = [{"id": "vid", "views": views}, {"id": "other", "views": 50000}]
            analytics.write_text(json.dumps({"part_two_requests": viewer_requests(videos, comments),
                                             "run_id": "test", "run_attempt": attempt}))
            return story_engine.select_next_story_plan()

        for plan in (check(999), check(viewer=False), check(video="other"), check(attempt="0")):
            self.assertNotEqual(plan["mode"], "auto_sequel")
        self.assertEqual(check()["series_id"], sid)
        finale = story_engine.generate_story_package(series_id=sid, part=2, use_llm=False)
        self.assertEqual(finale["episode_badge"], "PART 2")
        self.assertFalse(finale["next_part_hook"])
        story_engine.save_series_state(sid, finale, finale)
        self.assertNotEqual(check(10000)["mode"], "auto_sequel")
        with self.assertRaises(ValueError):
            story_engine.generate_story_package(series_id=sid, part=3, use_llm=False)

    def test_missing_finale_is_deferred_only_for_automatic_releases(self):
        original = story_engine.generate_story_package(planned=weekly_planner.scheduled_story("2026-12-12"))
        original["youtube_video_id"] = "forest"
        sid = original["series_id"]
        story_engine.save_series_state(sid, original, original)
        analytics = config.ensure_dirs()["analytics_dir"] / "channel_insights.json"
        analytics.write_text(json.dumps({
            "run_id": "test", "run_attempt": "1",
            "part_two_requests": [{"video_id": "forest", "views": 1000, "comment_id": "c"}],
        }))
        args = dict(fmt="short", genre=original["genre"], topic="finale", use_llm=True,
                    series_id=sid, part=2, planned=None)
        with patch.object(story_engine, "_gemini_story", return_value=None):
            with self.assertRaises(story_engine.SequelUnavailable):
                team_runner._prepare_daily_story(**args, automatic=False)
            fallback = team_runner._prepare_daily_story(**args, automatic=True)
        self.assertNotEqual(fallback["series_id"], sid)
        self.assertIsNone(fallback["episode_badge"])
        self.assertEqual(story_engine.select_next_story_plan()["series_id"], sid)

    def test_automatic_draft_rejected_before_audio(self):
        bad = story_engine.generate_story_package(planned=weekly_planner.scheduled_story("2026-12-12"))
        bad["beats"][0]["vo"] = "मरे।"
        clean = story_engine.generate_story_package(planned=weekly_planner.scheduled_story("2026-12-13"))
        with patch.object(team_runner, "generate_story_package", side_effect=[bad, clean]) as generate:
            chosen = team_runner._prepare_daily_story("short", None, "story", True, None, 1, None, True)
        self.assertIs(chosen, clean)
        self.assertFalse(generate.call_args.kwargs["use_llm"])

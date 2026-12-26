"""Regressions for dated releases, preflight and viewer-requested finales."""
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.yt_studio import config, editorial, story_engine, team_runner, weekly_planner, youtube_api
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
        self.assertEqual(entries[1]["story_id"], "zombie-platform")
        self.assertEqual(entries[0]["publish_at_local"][11:16], "23:59")
        self.assertEqual(entries[0]["facebook_slot_ist"], "23:59")
        self.assertIn(entries[1]["publish_at_local"][11:16], ("18:30", "19:30", "20:30", "21:15"))
        self.assertIn(entries[1]["facebook_slot_ist"], ("19:30", "20:15", "21:00", "21:45"))
        self.assertIsNone(weekly_planner.scheduled_story("2026-12-21"))
        now = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
        calendar = weekly_planner.build_weekly_calendar(start_utc=now)["calendar"]
        entries = [row for row in calendar["schedule"] if row["format"] == "short"]
        self.assertEqual([r["story_id"] for r in entries], [
            "photo-dec26", "zombie-mela-part-1", "shadow-dec26", "zombie-mela-part-2",
            "chalk-dec26", "zombie-mela-part-3", "tape-dec26",
        ])
        for row in entries:
            plan = weekly_planner.scheduled_story(row["date"])
            pkg = story_engine.generate_story_package(planned=plan)
            self.assertEqual(row["story_id"], pkg["id"])
            if plan.get("arc"):
                self.assertEqual(pkg["episode_badge"], f"PART {plan['part']}")
                pkg["youtube_video_id"] = pkg["id"]
                story_engine.save_series_state(pkg["series_id"], pkg, pkg)
            else:
                self.assertIsNone(pkg["episode_badge"])
            self.assertEqual(len(pkg["scored_hooks"]), 5)
            self.assertEqual(len(pkg["scored_titles"]), 10)
            hook = " ".join(b["subtitle"] for b in pkg["beats"][:2])
            self.assertEqual(row["hook_formula"], hook)
            self.assertEqual(pkg["winning_hook"]["hook"], hook)
            self.assertIn(pkg["winning_hook"], pkg["top_two_hooks"])
            self.assertIn(pkg["winning_package"], pkg["top_three_titles"])
            for pair in pkg["scored_titles"]:
                headline, separator, label = pair["title"].partition(" | ")
                self.assertTrue(separator and label)
                self.assertLessEqual(len(headline), 40)
                self.assertFalse(story_engine.check_title(headline, pair["thumb"])["issues"])
                self.assertFalse([issue for issue in pair["issues"] if issue[0] != "mobile"])
                if plan.get("arc"):
                    self.assertEqual(label, f"Zombie Mela Part {plan['part']}")
            seo = team_runner._build_seo_package(pkg, None)
            self.assertEqual(row["title_angle"], seo["title"])
            self.assertTrue(seo["description"].startswith(hook))
            self.assertEqual(seo["thumbnail_text"], plan["thumb"])
            self.assertNotIn("#part", seo["description"].lower())
            self.assertEqual(audit_monetization_compliance(pkg, seo)["full_script_ad_flags"], [])
        self.assertTrue(story_engine.load_series_state("zombie-mela")["completed"])
        self.assertFalse(editorial.history())

    def test_failed_chapter_retry_recovery_and_carryover(self):
        with patch.object(editorial, "SERIES_DAYS", {1, 3, 5}):
            read = weekly_planner.scheduled_story
            def due(n):
                day = date(2026, 12, n)
                return editorial.approved_chapter(day, read(day.isoformat()), read)
            with self.assertRaises(ValueError):
                story_engine.generate_story_package(planned=read("2026-12-17"))
            story_engine.generate_story_package(planned=due(15))
            self.assertIsNone(story_engine.load_series_state("zombie-mela"))
            self.assertEqual(due(17)["part"], 1)
            info = {"recent_uploads": [{"id": "a", "title": due(15)["title"]}],
                    "run_id": "old", "run_attempt": "1"}
            editorial.recover_approved_history(info, read)
            self.assertEqual(due(17)["part"], 1)
            info["run_id"] = "test"
            editorial.recover_approved_history(info, read)
            self.assertEqual(due(19)["part"], 2)
            self.assertEqual(due(20)["id"], "tape-dec26")
            pkg = story_engine.generate_story_package(planned=due(19))
            pkg["youtube_video_id"] = "b"
            story_engine.save_series_state(pkg["series_id"], pkg, pkg)
            self.assertEqual(due(22)["part"], 3)
            with self.assertRaises(ValueError):
                story_engine.generate_story_package(planned=read("2026-12-17"))

    def test_spoken_openings_include_both_halves_of_the_hook(self):
        from src.yt_studio.audio_engine import _normalize_vo_for_hindi_tts
        openings = {
            14: ("बच्ची मुस्कुराई", "बचाओ"),
            15: ("झूले से चीखा", "एक भी नहीं मुड़ा"),
            16: ("हाथ हिलाना बंद", "आठ सेकंड बाद"),
            17: ("जूता चमका", "चिंटू, स्टैचू"),
            18: ("रसोई", "उनकी आवाज़"),
            19: ("बीस सेकंड", "दस सेकंड"),
            20: ("छह साल से लापता", "अकेली आना"),
        }
        for day, phrases in openings.items():
            beats = weekly_planner.scheduled_story(f"2026-12-{day}")["beats"]
            for beat, phrase in zip(beats[:2], phrases, strict=True):
                self.assertIn(phrase, _normalize_vo_for_hindi_tts(beat["vo"]))
                self.assertTrue(beat["directed"] and beat["prompt"].strip())

    def test_rank_and_resume_original_trilogy(self):
        row = dict(id="train", name="Aakhri Train", genre="rail", cover="BHAAGO",
                   hook="Aaj tum station par akele kyun khade ho?", cast="Ravi", rule="wait", stakes="family",
                   outline=["Ravi boards the empty train to look for his sister.",
                            "The guard recognizes her ticket and stops the train.",
                            "A signal reveals where she got off and Ravi finds her."])
        cold = dict(row, id="tunnel", name="Aakhri Tunnel", genre="tunnel", outline=row["outline"][:1])
        intel = {"playbook": {"hot_subgenres": [["rail", 3]]}, "insights": {}}
        rows = [cold, dict(row, name="Flat Lockdown"), dict(row, cover="Train"), row]
        ranked = editorial.rank_briefs(rows, intel, True)
        self.assertEqual([b["id"] for b in ranked], ["train", "tunnel"])
        recent = {"insights": {"recent_uploads": [{"title": "Signal | Aakhri Train Part 3"}]}}
        self.assertEqual(editorial.rank_briefs([row], recent, True), [])
        self.assertEqual([b["id"] for b in editorial.rank_briefs(rows, intel, False)], ["tunnel"])
        arc = ranked[0]
        with patch.object(editorial, "SERIES_DAYS", {1, 3, 5}):
            with patch.object(editorial, "_pitch_candidates", return_value=rows):
                self.assertEqual(editorial.choose_brief(date(2026, 12, 22), intel), (arc, 1))
                self.assertEqual(editorial.choose_brief(date(2026, 12, 23), intel)[0]["id"], "tunnel")
            with patch.object(story_engine, "_gemini_story", return_value=None):
                with self.assertRaises(story_engine.SequelUnavailable):
                    story_engine.generate_story_package(brief=arc)
            self.assertFalse(editorial.history())
            for part in range(1, 4):
                if part > 1:
                    self.assertEqual(editorial.choose_brief(date(2026, 12, 24), intel), (arc, part))
                story = dict(row, topic="Ravi", part=part, titles=[["Signal", "KAHAN"]],
                             hooks=[row["hook"], "Tumhare paas sirf 40 second hain. Ab tum kya karoge?"],
                             beats=[{"vo": "शब्द " * 11} for _ in range(12)])
                story["beats"][0]["subtitle"] = "Aaj tum station par"
                story["beats"][1]["subtitle"] = "akele kyun khade ho?"
                with patch.object(story_engine, "_gemini_story", return_value=story):
                    pkg = story_engine.generate_story_package(brief=arc, part=part)
                self.assertEqual(pkg["winning_package"]["title"], f"Signal | Aakhri Train Part {part}")
                self.assertEqual(pkg["winning_hook"]["hook"], row["hook"])
                pkg["youtube_video_id"] = str(part)
                story_engine.save_series_state("train", pkg, pkg)
            self.assertFalse(editorial.history())

    def test_retired_story_excluded_from_automatic_fallback_and_scout(self):
        playbook = {"researched_topic_pool": [{"genre": "zombie_survival", "topic": "Flat Lockdown"}]}
        genre, topic = story_engine._pick_daily_grounded_topic("zombie_survival", playbook)
        self.assertFalse(editorial.REJECTED.search(topic))
        for seed in range(5):
            pkg = story_engine.generate_story_package(genre=genre, seed=seed, use_llm=False)
            self.assertFalse(editorial.REJECTED.search(pkg["topic"]))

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

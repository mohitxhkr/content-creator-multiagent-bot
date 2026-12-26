"""Unit & integration tests for YouTube Studio tools, scheduler, triage, and story engine."""
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "yt_tools"))
sys.path.insert(0, str(ROOT))

# pyrefly: ignore[missing-import]
from hookscore import score_hooks_list  # noqa: E402
# pyrefly: ignore[missing-import]
from title import check as check_title  # noqa: E402
# pyrefly: ignore[missing-import]
from deadair import analyze_cues, load as load_srt  # noqa: E402
# pyrefly: ignore[missing-import]
from chapters import build_chapters  # noqa: E402
# pyrefly: ignore[missing-import]
from retention import analyze_retention  # noqa: E402
# pyrefly: ignore[missing-import]
from swipe import rank_outliers  # noqa: E402
from src.yt_studio.best_time import evaluate_viral_momentum, next_best_publish_at  # noqa: E402
from src.yt_studio.story_engine import generate_story_package  # noqa: E402
from src.yt_studio.youtube_api import triage_comments  # noqa: E402


class TestStudioTools(unittest.TestCase):
    def setUp(self):
        # Generating test episodes must never update the studio's series history.
        root = self.enterContext(tempfile.TemporaryDirectory())
        # Keep module imports pointed at real assets even when running this file alone.
        def test_dirs(cfg):
            dirs = {key: Path(root) / rel for key, rel in cfg["paths"].items()}
            for directory in dirs.values():
                directory.mkdir(parents=True, exist_ok=True)
            return dirs
        self.enterContext(patch("src.yt_studio.weekly_planner.ensure_dirs", test_dirs))
        self.enterContext(patch("src.yt_studio.story_engine.ROOT_DIR", Path(root)))

    def test_hookscore_hindi_and_english(self):
        hooks = [
            "Hey guys welcome back to my amazing channel today",
            "Raat ke 2:14 baje tumhare hospital floor par sirf ek lifeline bachi hai — Ward -2 khul chuka hai.",
        ]
        res = score_hooks_list(hooks)
        self.assertEqual(len(res), 2)
        self.assertGreater(res[0]["verdict"], res[1]["verdict"])
        self.assertIn("2:14", res[0]["hook"])

    def test_title_linter_detects_duplication(self):
        bad = check_title("Hospital Ward -2 Khul Gaya", thumb="HOSPITAL WARD")
        good = check_title("2:14 AM Hospital Quarantine: 40 Seconds to Survive", thumb="LOCKED INSIDE")
        self.assertGreater(good["score"], bad["score"])
        self.assertTrue(any(k == "duplicate" for k, _ in bad["issues"]))

    def test_deadair_and_chapters(self):
        srt = (
            "1\n00:00:00,000 --> 00:00:05,000\nRaat ke do baje lights band ho gayi.\n\n"
            "2\n00:00:05,200 --> 00:00:11,000\nHospital corridor bilkul khaali hai.\n\n"
            "3\n00:00:12,500 --> 00:00:18,000\nRule number ek bilkul chup raho.\n\n"
            "4\n00:00:18,200 --> 00:00:25,000\nFlashlight band karke kone mein chhup jao.\n\n"
            "5\n00:00:26,800 --> 00:00:34,000\nTabhi lift ka darwaza dheere se khulta hai.\n\n"
            "6\n00:00:34,200 --> 00:00:42,000\nAb tumhare paas sirf do raaste hain.\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.srt"
            p.write_text(srt, encoding="utf-8")
            cues = load_srt(str(p))
            edl = analyze_cues(cues, floor=0.45)
            self.assertGreaterEqual(len(edl["cuts"]), 2)
            ch = build_chapters(cues, target=3)
            self.assertTrue(ch["valid"])
            self.assertEqual(ch["chapters"][0]["label"], "00:00")
            self.assertGreaterEqual(len(ch["chapters"]), 3)

    def test_retention_analysis(self):
        rows = [(float(i * 10), max(20.0, 100.0 - i * 7.5)) for i in range(11)]
        res = analyze_retention(rows, dur=100.0)
        self.assertIn("hook_leak", res)
        self.assertGreater(len(res["cliffs"]), 0)

    def test_swipe_skips_thin_channels(self):
        rows = [
            {"channel": "BigHorror", "title": "7 Rules in Ward -2", "views": 10000, "url": "u1"},
            {"channel": "BigHorror", "title": "Last Metro 11:52 PM", "views": 12000, "url": "u2"},
            {"channel": "BigHorror", "title": "Highway Fog Trap", "views": 11000, "url": "u3"},
            {"channel": "BigHorror", "title": "300 Zombies Outside Shutter", "views": 45000, "url": "u4"},
            {"channel": "ThinChan", "title": "One Hit", "views": 99000, "url": "u5"},
        ]
        res = rank_outliers(rows, min_multiple=2.0)
        self.assertEqual(len(res["outliers"]), 1)
        self.assertEqual(res["outliers"][0]["channel"], "BigHorror")
        self.assertEqual(len(res["skipped_thin_channels"]), 1)

    def test_best_time_and_momentum(self):
        now = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
        slot = next_best_publish_at(fmt="short", now_utc=now)
        self.assertTrue(slot["publish_at_utc"].endswith("Z"))
        vids = [
            {"id": "1", "title": "A", "views": 1000},
            {"id": "2", "title": "B", "views": 1200},
            {"id": "3", "title": "C", "views": 1100},
            {"id": "4", "title": "D", "views": 3200},
        ]
        mom = evaluate_viral_momentum(vids, min_multiple=2.0)
        self.assertFalse(mom["trigger_followup"])
        self.assertEqual(mom["viral_hits"][0]["id"] if "id" in mom["viral_hits"][0] else mom["viral_hits"][0]["video_id"], "4")

    def test_comment_triage_and_story_package(self):
        tri = triage_comments([
            {"author": "u1", "text": "Option A! Part 2 kab aayega?"},
            {"author": "u2", "text": "Great 2D animation bhai"},
            {"author": "u3", "text": "Actually 11:52 ki train red line par nahi chalti"},
            {"author": "u4", "text": "total fake clickbait"},
        ])
        self.assertEqual(tri["counts"]["questions"], 1)
        self.assertEqual(tri["counts"]["praise"], 1)
        self.assertEqual(tri["counts"]["corrections"], 1)
        self.assertEqual(tri["counts"]["bait"], 1)
        self.assertIsNotNone(tri["pin_candidate"])

        pkg = generate_story_package(fmt="short", genre="zombie_survival", use_llm=False)
        self.assertEqual(len(pkg["top_two_hooks"]), 2)
        self.assertEqual(len(pkg["top_three_titles"]), 3)

    def test_standalone_has_no_part_label_or_sequel_promise(self):
        p1 = generate_story_package(fmt="short", series_id="hospital-ward-minus-two", use_llm=False)
        self.assertIsNone(p1["episode_badge"])
        self.assertFalse(p1["next_part_hook"])
        self.assertNotIn("पार्ट", p1["beats"][-1]["vo"])
        self.assertNotIn("PART 2", str(p1["beats"][-1]))
        with self.assertRaisesRegex(ValueError, "1,000"):
            generate_story_package(fmt="short", series_id="hospital-ward-minus-two", part=2, use_llm=False)

    def test_pro_thumbnail_render_offline(self):
        from src.yt_studio.thumbnail_gen import generate_thumbnail
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "thumb.png"
            res = generate_thumbnail("MAT KHOLNA", "hospital_corridor", out, use_ai=False, episode_badge="S1 • PART 1")
            self.assertTrue(res.exists())
            self.assertGreater(res.stat().st_size, 5000)

    def test_hindi_tts_normalization_and_profiles(self):
        from src.yt_studio.audio_engine import _beat_voice_profile, _normalize_vo_for_hindi_tts
        norm = _normalize_vo_for_hindi_tts("Shutter girao! Guard ka phone Ward minus-two mein lock ho gaya — TUMHARA bunker B3!")
        self.assertIn("शटर", norm)
        self.assertIn("गार्ड", norm)
        self.assertIn("फ़ोन", norm)
        self.assertIn("माइनस टू", norm)
        self.assertIn("तुम्हारा", norm)
        self.assertIn("बंकर", norm)
        self.assertIn("बी थ्री", norm)
        w = _beat_voice_profile({"sfx": "breath", "vo": "saans dheemi rakho"}, "+8%", "+0Hz")
        d = _beat_voice_profile({"tone": "dread", "vo": "raat ke do chaudah baje"}, "+8%", "+0Hz")
        p = _beat_voice_profile({"tone": "panic", "vo": "teen sau infected"}, "+8%", "+0Hz")
        s = _beat_voice_profile({"sfx": "slam", "vo": "Jaldi!"}, "+8%", "+0Hz")
        self.assertEqual(w["tone"], "whisper")
        self.assertEqual(d["tone"], "dread")
        self.assertEqual(p["tone"], "panic")
        self.assertEqual(s["tone"], "shout")
        self.assertLess(w["sarvam_pace"], d["sarvam_pace"])
        self.assertLess(w["sarvam_pitch"], 0.0)
        self.assertGreater(s["sarvam_pitch"], 0.0)

    def test_sarvam_bulbul_v4_anand_tts(self):
        import base64
        from unittest.mock import MagicMock, patch
        from src.yt_studio import audio_engine as ae

        ae._sarvam_beat._disabled = False
        ae._sarvam_beat._resolved_combo = None
        fake_mp3 = b"ID3SARVAMTEST"
        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {"audios": [base64.b64encode(fake_mp3).decode("ascii")]}

        with tempfile.TemporaryDirectory() as td, patch("requests.post", return_value=mock_resp) as post_fn:
            out_mp3 = Path(td) / "story.mp3"
            ok = ae._sarvam_beat(
                "रात के दो चौदह बजे...",
                out_mp3,
                api_key="test_sarvam_key",
                model="bulbul:v4-flash",
                speaker="shubh_hi_stories_dramatic",
                pace=0.87,
                pitch=-0.10,
                loudness=0.90,
                temperature=0.75,
            )
            self.assertTrue(ok)
            self.assertEqual(out_mp3.read_bytes(), fake_mp3)
            _, kwargs = post_fn.call_args
            self.assertEqual(kwargs["headers"]["api-subscription-key"], "test_sarvam_key")
            self.assertEqual(kwargs["json"]["model"], "bulbul:v4-flash")
            self.assertEqual(kwargs["json"]["speaker"], "shubh_hi_stories_dramatic")
            self.assertEqual(kwargs["json"]["language_code"], "hi-IN")
            self.assertGreater(kwargs["json"]["temperature"], 0.7)
            ae._sarvam_beat._resolved_combo = None

    def test_monetization_audit_and_original_stories(self):
        from src.yt_studio.story_engine import generate_story_package
        from src.yt_studio.monetization_guard import audit_monetization_compliance

        for fmt, sid in (
            ("short", "midnight-chakwa-bypass"),
            ("short", "lift-floor-14-anomaly"),
            ("long", "tara-talkies-night-show"),
        ):
            pkg = generate_story_package(fmt=fmt, series_id=sid, use_llm=False)
            self.assertEqual(pkg["series_id"], sid)
            hook_text = pkg["winning_hook"]["hook"]
            seo = {
                "title": pkg["winning_package"]["title"],
                "description": (
                    f"{hook_text}\n\n"
                    "[Original 2D Animated Mystery & Horror Fiction — Made for Entertainment Only]"
                ),
            }
            audit = audit_monetization_compliance(pkg, seo)
            self.assertTrue(audit["ypp_ready"], msg=f"{sid} failed ypp_ready: {audit}")
            self.assertEqual(audit["ad_suitability"], "GREEN", msg=f"{sid} failed ad_suitability: {audit}")
            self.assertEqual(audit["early_30s_ad_flags"], [])
            self.assertFalse(audit["synthetic_disclosure_required"])

        legacy = generate_story_package(fmt="short", series_id="hospital-ward-minus-two", use_llm=False, seed=0)
        legacy_audit = audit_monetization_compliance(
            legacy,
            {"title": legacy["winning_package"]["title"], "description": legacy["winning_hook"]["hook"]},
        )
        self.assertEqual(legacy_audit["ad_suitability"], "GREEN")
        flagged = audit_monetization_compliance(legacy, {"title": "maut"})
        self.assertEqual(flagged["ad_suitability"], "YELLOW_RISK")
        self.assertIn("maut", flagged["early_30s_ad_flags"])

    def test_thumbnail_uses_respective_video_frames_and_splits_cleanly(self):
        import numpy as np
        from PIL import Image
        from src.yt_studio.thumbnail_gen import generate_thumbnail, rebuild_thumbnail_for_episode

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ep_dir = root / "ep_chakwa"
            frames_dir = ep_dir / "frames"
            frames_dir.mkdir(parents=True)

            # Synthetic 9:16 video frames: beat_00 purple mystery highway, beat_01 orange-beanie + pale face hero closeup on right
            f0 = frames_dir / "beat_00_ai.png"
            f1 = frames_dir / "beat_01_ai.png"
            img0 = Image.new("RGB", (540, 960), (22, 85, 65))
            img1 = Image.new("RGB", (540, 960), (16, 26, 48))
            # Draw high-contrast orange beanie + pale face on upper-right area
            arr1 = np.array(img1)
            arr1[180:290, 270:460] = [235, 100, 20]   # beanie
            arr1[290:430, 270:460] = [230, 225, 225]  # pale face
            Image.fromarray(arr1).save(f1)
            img0.save(f0)

            out_thumb = ep_dir / "direct_thumb.png"
            beats = [
                {"scene": "highway_dark", "threat": {"kind": "entity_near"}, "prompt": "dark eerie forest milestone"},
                {"scene": "face_closeup_fear", "protagonist": {"expr": "terrified"}, "prompt": "closeup shocked face"},
            ]
            generate_thumbnail(
                thumb_text="MAT MUDNA",
                scene="highway_dark",
                out_path=out_thumb,
                use_ai=False,
                episode_badge="EPISODE 1",
                beats=beats,
                video_frames=[[f0], [f1]],
            )
            self.assertTrue(out_thumb.exists())
            with Image.open(out_thumb) as res_im:
                self.assertEqual(res_im.size, (1280, 720))
                res_arr = np.asarray(res_im.convert("RGB"))
                # Verify left half reflects emerald/teal f0 hue rather than unrelated hospital frames
                left_green = float(res_arr[:450, :450, 1].mean())
                left_blue = float(res_arr[:450, :450, 2].mean())
                self.assertGreater(left_green, left_blue)

            # Verify rebuild_thumbnail_for_episode picks up episode_dir's own report & frames cleanly
            (ep_dir / "episode_report.json").write_text(
                json.dumps({
                    "story_id": "midnight-chakwa-bypass",
                    "format": "short",
                    "episode_badge": "FOLKLORE • P1",
                    "seo": {"title": "Chakwa Bypass Loop", "thumbnail_text": "MAT MUDNA"},
                }),
                encoding="utf-8",
            )
            rebuilt = rebuild_thumbnail_for_episode(ep_dir, use_ai=False)
            self.assertTrue(Path(rebuilt["thumbnail_path"]).exists())
            self.assertEqual(rebuilt["frames_used"], 2)

    def test_viral_playbook_channel_monitor_and_weekly_calendar(self):
        from datetime import datetime, timezone
        from src.yt_studio.viral_scout import analyze_viral_playbook
        from src.yt_studio.channel_monitor import analyze_channel_winners, draft_comment_reply
        from src.yt_studio.weekly_planner import build_weekly_calendar

        sample_rows = [
            {
                "channel": "Scary Pumpkin",
                "title": "Chakwa Horror Story | Hindi Horror Stories",
                "views": 3960535,
                "url": "https://youtube.com/watch?v=x1",
            },
            {
                "channel": "Khooni Monday",
                "title": "Haunted Apsara Talkies E350 | Horror Story in Hindi",
                "views": 3882899,
                "url": "https://youtube.com/watch?v=x2",
            },
        ]
        pb = analyze_viral_playbook(sample_rows, {"outliers": []})
        self.assertEqual(len(pb["available_21_formulas"]), 21)
        self.assertGreaterEqual(len(pb["viral_examples_analyzed"]), 2)
        self.assertIn("observed_title_signals", pb["viral_examples_analyzed"][0])
        self.assertIn("thumbnail_blueprint", pb["viral_examples_analyzed"][0])

        winners = analyze_channel_winners([
            {"id": "v1", "title": "1:18 AM Chakwa Bypass: Ek Hi Tapri 3 Baar Kyun Aayi?", "format": "short", "duration_sec": 106, "views": 18500, "likes": 1200, "comments": 95},
            {"id": "v2", "title": "Metro Train Skip", "format": "short", "duration_sec": 62, "views": 1200, "likes": 45, "comments": 4},
        ])
        self.assertEqual(winners["best_video"]["id"], "v1")
        self.assertIn("open_question", winners["winning_pattern"]["winning_title_traits"])

        q_rep = draft_comment_reply("Bhai Part 2 kab aayega mirror mein kaun tha?", "questions", "Chakwa Bypass")
        self.assertIsNotNone(q_rep)
        self.assertLessEqual(len(q_rep.split()), 30)
        self.assertIsNone(draft_comment_reply("fake clickbait bakwas", "bait", "Chakwa Bypass"))

        cal_res = build_weekly_calendar(days=7, start_utc=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc))
        cal = cal_res["calendar"]
        self.assertEqual(cal["weekly_targets"]["shorts_per_week"], 7)
        self.assertEqual(cal["weekly_targets"]["long_per_week"], 2)
        self.assertTrue(Path(cal_res["md_path"]).exists())

    def test_cross_platform_social_slots_monetization_and_meta_upload(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import MagicMock, patch
        from src.yt_studio.best_time import next_best_social_slots
        from src.yt_studio.config import load_config
        from src.yt_studio.monetization_guard import audit_cross_platform_monetization
        from src.yt_studio.story_engine import generate_story_package
        from src.yt_studio.team_runner import _build_social_packages
        from src.yt_studio import meta_api

        now = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)  # 11:30 AM IST
        slots = next_best_social_slots(fmt="short", now_utc=now)
        self.assertEqual(set(slots.keys()), {"youtube", "instagram", "facebook"})
        self.assertIn("publish_at_unix", slots["facebook"])
        self.assertTrue(any(t in slots["youtube"]["publish_at_local"] for t in ("18:30", "19:30", "20:30", "21:15")))
        self.assertTrue(any(t in slots["instagram"]["publish_at_local"] for t in ("20:00", "20:45", "21:30", "22:00")))
        self.assertTrue(any(t in slots["facebook"]["publish_at_local"] for t in ("19:30", "20:15", "21:00", "21:45")))

        pkg = generate_story_package(fmt="short", series_id="midnight-chakwa-bypass", use_llm=False)
        seo = {
            "title": pkg["winning_package"]["title"],
            "description": f"{pkg['winning_hook']['hook']}\n\n[Original 2D Animated Mystery & Horror Fiction — Made for Entertainment Only]",
        }
        social = _build_social_packages(pkg, seo, load_config())
        self.assertLessEqual(len(social["instagram"]["hashtags"]), 5)
        self.assertNotIn("subscribe", social["instagram"]["caption"].lower())
        self.assertNotIn("youtube", social["facebook"]["caption"].lower())

        audit = audit_cross_platform_monetization(pkg, seo, social_packages=social, reel_duration_sec=86.0)
        self.assertTrue(audit["all_platforms_ready"], msg=f"Audit failed: {audit}")
        self.assertEqual(audit["meta_warnings"], [])

        bad_audit = audit_cross_platform_monetization(
            pkg,
            seo,
            social_packages={"instagram": {"caption": "Subscribe on YouTube now! #a #b #c #d #e #f #g"}},
            reel_duration_sec=106.0,
        )
        self.assertFalse(bad_audit["meta_monetization_ready"])
        self.assertGreaterEqual(len(bad_audit["meta_warnings"]), 3)

        # Test Meta Graph API Facebook native schedule & Instagram queue -> flush publish with mocked HTTP
        with tempfile.TemporaryDirectory() as td, patch.dict(
            "os.environ",
            {
                "META_ACCESS_TOKEN": "meta_tok",
                "META_FB_PAGE_ID": "111",
                "META_IG_USER_ID": "222",
                "CLOUDINARY_URL": "",
                "CLOUDINARY_CLOUD_NAME": "",
                "CLOUDINARY_UPLOAD_PRESET": "",
                "R2_ENDPOINT_URL": "",
                "IG_PUBLIC_VIDEO_BASE_URL": "",
            },
        ):
            mp4 = Path(td) / "test_reel.mp4"
            mp4.write_bytes(b"FAKE_MP4_BYTES")
            q_dir = Path(td) / "ig_q"

            fb_start = MagicMock(status_code=200)
            fb_start.json.return_value = {"video_id": "fb_vid_1", "upload_url": "https://rupload.facebook.com/up/1"}
            fb_up = MagicMock(status_code=200)
            fb_fin = MagicMock(status_code=200)

            with patch("src.yt_studio.meta_api.requests.post", side_effect=[fb_start, fb_up, fb_fin]) as post_mock:
                fb_res = meta_api.upload_facebook_reel(
                    mp4,
                    social["facebook"]["caption"],
                    publish_at_unix=slots["facebook"]["publish_at_unix"],
                    mode="scheduled",
                )
                self.assertTrue(fb_res["uploaded"])
                self.assertEqual(fb_res["facebook_video_id"], "fb_vid_1")
                self.assertEqual(post_mock.call_args_list[2].kwargs["data"]["video_state"], "SCHEDULED")

            due_utc = (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
            ig_q = meta_api.upload_instagram_reel(
                mp4,
                social["instagram"]["caption"],
                publish_at_utc=due_utc,
                mode="scheduled",
                queue_dir=q_dir,
            )
            self.assertTrue(ig_q["queued"])

            ig_init = MagicMock(status_code=200)
            ig_init.json.return_value = {"id": "cont_9", "uri": "https://rupload.facebook.com/ig/cont_9"}
            ig_up = MagicMock(status_code=200)
            ig_stat = MagicMock(status_code=200)
            ig_stat.json.return_value = {"status_code": "FINISHED"}
            ig_pub = MagicMock(status_code=200)
            ig_pub.json.return_value = {"id": "ig_med_99"}

            with patch("src.yt_studio.meta_api.requests.post", side_effect=[ig_init, ig_up, ig_pub]), patch(
                "src.yt_studio.meta_api.requests.get", return_value=ig_stat
            ):
                flushed = meta_api.flush_instagram_queue(now_utc=now, queue_dir=q_dir)
                self.assertEqual(len(flushed["published"]), 1)
                self.assertEqual(flushed["published"][0]["instagram_media_id"], "ig_med_99")

            # Verify full-1080p video_url async pull mode skips rupload when hosting URL is configured
            with patch.dict(
                os.environ,
                {
                    "META_ACCESS_TOKEN": "tok",
                    "META_IG_USER_ID": "ig_1",
                    "IG_PUBLIC_VIDEO_BASE_URL": "https://cdn.example.com/reels",
                    "IG_PUBLIC_VIDEO_ROOT": str(Path(td)),
                },
                clear=False,
            ):
                self.assertTrue(meta_api.has_ig_video_hosting())
                url_init = MagicMock(status_code=200)
                url_init.json.return_value = {"id": "cont_url_1"}
                url_pub = MagicMock(status_code=200)
                url_pub.json.return_value = {"id": "ig_url_77"}
                with patch("src.yt_studio.meta_api.requests.post", side_effect=[url_init, url_pub]) as url_post, patch(
                    "src.yt_studio.meta_api.requests.get", return_value=ig_stat
                ):
                    res_hd = meta_api.upload_instagram_reel(mp4, "Full HD Reel", mode="public", queue_dir=q_dir)
                self.assertTrue(res_hd["uploaded"])
                self.assertEqual(res_hd["transport"], "video_url")
                self.assertEqual(url_post.call_args_list[0].kwargs["data"]["video_url"], "https://cdn.example.com/reels/test_reel.mp4")

    def test_grounded_stories_and_ig_immediate_on_schedule(self):
        from unittest.mock import patch
        from src.yt_studio.story_engine import generate_story_package
        from src.yt_studio.team_runner import _distribute_multi_platform
        from src.yt_studio.config import load_config

        lh = generate_story_package(fmt="short", series_id="haunted-lighthouse-cyclone-shift", use_llm=False)
        zb = generate_story_package(fmt="short", series_id="apartment-quarantine-outbreak-day1", use_llm=False)
        self.assertEqual(lh["genre"], "wilderness_survival")
        self.assertEqual(zb["genre"], "zombie_survival")

        # Exercise use_llm=True intelligence + grounded topic selection path cleanly in temp dir
        with tempfile.TemporaryDirectory() as tmp_story, patch.dict(
            os.environ, {"GEMINI_API_KEY": ""}, clear=False
        ), patch("src.yt_studio.story_engine.ROOT_DIR", Path(tmp_story)), patch(
            "src.yt_studio.story_engine._cloudflare_llama_story", return_value=None
        ):
            auto_pkg = generate_story_package(fmt="short", use_llm=True)
            self.assertIn("winning_hook", auto_pkg)
            self.assertIn("winning_package", auto_pkg)

        cfg = load_config()
        self.assertTrue(cfg["publishing"].get("instagram_immediate_on_schedule"))

        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            dummy_vid = p / "dummy.mp4"
            dummy_vid.write_bytes(b"MP4")
            dummy_thumb = p / "thumb.png"
            dummy_thumb.write_bytes(b"PNG")
            with patch("src.yt_studio.team_runner.prepare_reel_mp4", side_effect=lambda s, o, **k: (Path(o).write_bytes(b"REEL"), {"reel_path": str(o), "duration_sec": 60.0})[1]), patch(
                "src.yt_studio.team_runner.upload_video_package", return_value={"mode": "scheduled", "uploaded": False}
            ) as yt_m, patch(
                "src.yt_studio.team_runner.upload_instagram_reel", return_value={"mode": "public", "uploaded": True}
            ) as ig_m, patch(
                "src.yt_studio.team_runner.upload_facebook_reel", return_value={"mode": "scheduled", "uploaded": True}
            ) as fb_m:
                _distribute_multi_platform(
                    work_dir=p,
                    fmt="short",
                    pkg=lh,
                    seo={"title": lh["winning_package"]["title"], "description": lh["winning_hook"]["hook"], "tags": ["horror"]},
                    primary_mp4=dummy_vid,
                    thumb_path=dummy_thumb,
                    repurposed_shorts=[],
                    beats_timings=None,
                    frame_paths=None,
                    publish_mode="scheduled",
                    platforms=["youtube", "instagram", "facebook"],
                    cfg=cfg,
                )
            self.assertEqual(yt_m.call_args.kwargs["mode"], "scheduled")
            self.assertEqual(fb_m.call_args.kwargs["mode"], "scheduled")
            self.assertEqual(ig_m.call_args.kwargs["mode"], "public")

    def test_cloud_ai_frame_fallbacks(self):
        import base64
        import io
        from unittest.mock import MagicMock, patch
        from PIL import Image
        from src.yt_studio.visual_generator import (
            _try_cloudflare_flux_frame,
            _try_pollinations_frame,
            generate_story_frames,
        )

        # Build valid 1024x1024 sample image bytes matching Cloudflare flux-1-schnell output
        buf = io.BytesIO()
        Image.new("RGB", (1024, 1024), (24, 34, 48)).save(buf, format="PNG")
        img_bytes = buf.getvalue()
        b64_img = base64.b64encode(img_bytes).decode("ascii")

        cf_resp = MagicMock(status_code=200)
        cf_resp.json.return_value = {"success": True, "result": {"image": b64_img}}

        beats = [{"scene": "hospital_corridor", "hud": {"battery": 45}, "protagonist": {"expr": "scared"}}]
        with tempfile.TemporaryDirectory() as td, patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "",
                "CLOUDFLARE_ACCOUNT_ID": "cf_acct_123",
                "CLOUDFLARE_API_TOKEN": "cf_tok_456",
                "POLLINATIONS_API_KEY": "",
            },
            clear=False,
        ), patch("src.yt_studio.visual_generator.requests.post", return_value=cf_resp) as cf_post:
            _try_cloudflare_flux_frame._disabled = False
            _try_cloudflare_flux_frame._resolved_account_id = ""
            frame_groups = generate_story_frames(beats, Path(td) / "frames", width=1080, height=1920)
            self.assertEqual(len(frame_groups), 1)
            out_file = frame_groups[0][0]
            self.assertTrue(out_file.name.endswith("_ai.png"))
            with Image.open(out_file) as im:
                self.assertEqual(im.size, (1080, 1920))
            self.assertIn("@cf/black-forest-labs/flux-2-klein-4b", cf_post.call_args.args[0])
            self.assertEqual(cf_post.call_args.kwargs["data"]["width"], "448")
            self.assertEqual(cf_post.call_args.kwargs["data"]["height"], "768")
            self.assertEqual(cf_post.call_args.kwargs["files"][0][0], "input_image_0")

        from src.yt_studio.visual_generator import _normalize_cloudflare_creds
        acct_u, tok_u = _normalize_cloudflare_creds(
            "https://dash.cloudflare.com/0123456789ABCDEF0123456789abcdef/workers-and-pages",
            "tok_secret_value_here",
        )
        self.assertEqual(acct_u, "0123456789abcdef0123456789abcdef")
        self.assertEqual(tok_u, "tok_secret_value_here")

        acct_s, tok_s = _normalize_cloudflare_creds("very_long_cf_api_token_over_36_chars_1234", "fedcba9876543210fedcba9876543210")
        self.assertEqual(acct_s, "fedcba9876543210fedcba9876543210")
        self.assertEqual(tok_s, "very_long_cf_api_token_over_36_chars_1234")

        err_7003 = MagicMock(status_code=404, text='{"success":false,"errors":[{"code":7003,"message":"Could not route"}]}')
        accts_ok = MagicMock(status_code=200)
        accts_ok.json.return_value = {"success": True, "result": [{"id": "fedcba9876543210fedcba9876543210"}]}
        with tempfile.TemporaryDirectory() as td, patch.dict(
            os.environ,
            {
                "CLOUDFLARE_ACCOUNT_ID": "00000000000000000000000000000000",
                "CLOUDFLARE_API_TOKEN": "cf_tok_valid_1234567890",
            },
            clear=False,
        ), patch("src.yt_studio.visual_generator.requests.post", side_effect=[err_7003, cf_resp]) as cf_retry, patch(
            "src.yt_studio.visual_generator.requests.get", return_value=accts_ok
        ):
            _try_cloudflare_flux_frame._disabled = False
            _try_cloudflare_flux_frame._resolved_account_id = ""
            ok_retry = _try_cloudflare_flux_frame(
                "storm lighthouse stairwell", Path(td) / "retry.png", 1080, 1920, ref_images=[Path("config/hero_ref.png")]
            )
            self.assertTrue(ok_retry)
            self.assertIn("fedcba9876543210fedcba9876543210", cf_retry.call_args_list[-1].args[0])

        # Verify fallback cascade to flux-1-schnell without width/height when FLUX.2/img2img return 400
        err_400 = MagicMock(status_code=400, text="bad req")
        with tempfile.TemporaryDirectory() as td, patch.dict(
            os.environ,
            {
                "CLOUDFLARE_ACCOUNT_ID": "cf_acct_123",
                "CLOUDFLARE_API_TOKEN": "cf_tok_456",
            },
            clear=False,
        ), patch("src.yt_studio.visual_generator.requests.post", side_effect=[err_400, err_400, err_400, cf_resp]) as cf_fb:
            _try_cloudflare_flux_frame._disabled = False
            _try_cloudflare_flux_frame._resolved_account_id = ""
            ok_fb = _try_cloudflare_flux_frame(
                "dark hallway", Path(td) / "fb.png", 1080, 1920, ref_images=[Path("config/hero_ref.png")]
            )
            self.assertTrue(ok_fb)
            self.assertIn("@cf/black-forest-labs/flux-1-schnell", cf_fb.call_args_list[-1].args[0])
            self.assertNotIn("width", cf_fb.call_args_list[-1].kwargs["json"])

        pol_resp = MagicMock(status_code=200, content=img_bytes + b"0" * 5000, headers={"Content-Type": "image/png"})
        with tempfile.TemporaryDirectory() as td, patch.dict(
            os.environ,
            {"POLLINATIONS_API_KEY": "pk_test_123"},
            clear=False,
        ), patch("src.yt_studio.visual_generator.requests.get", return_value=pol_resp) as pol_get:
            _try_pollinations_frame._disabled = False
            pol_out = Path(td) / "pol.png"
            ok = _try_pollinations_frame("dark lighthouse stairwell", pol_out, 1080, 1920, seed=99)
            self.assertTrue(ok)
            with Image.open(pol_out) as im:
                self.assertEqual(im.size, (1080, 1920))
            self.assertIn("gen.pollinations.ai/image/", pol_get.call_args.args[0])

        from src.yt_studio.visual_generator import _build_scene_prompt, _select_beat_character_refs
        anchored = _build_scene_prompt({"scene": "lighthouse_tower", "prompt": "boy shining flashlight down spiral storm stairs"})
        self.assertIn("orange knit beanie", anchored)
        self.assertIn("spiral storm stairs", anchored)
        lh_default = _build_scene_prompt({"scene": "lighthouse_tower", "protagonist": {"expr": "terrified"}})
        self.assertIn("lighthouse", lh_default)

        g_refs, g_local = _select_beat_character_refs({"scene": "whisper_two_shot", "prompt": "boy and security guard"})
        self.assertEqual([p.name for p in g_refs], ["hero_ref.png"])
        self.assertEqual(g_local.name, "hero_ref.png")

        d_refs, d_local = _select_beat_character_refs({"scene": "apartment_peephole", "prompt": "neighbor holding crowbar"})
        self.assertEqual([p.name for p in d_refs], ["hero_ref.png"])
        self.assertEqual(d_local.name, "hero_ref.png")

        e_refs, e_local = _select_beat_character_refs(
            {"scene": "shutter_breach_hand", "prompt": "clawed monster hand reaching, no people", "threat": {"kind": "entity_close"}}
        )
        self.assertEqual([p.name for p in e_refs], ["hero_ref.png"])
        self.assertEqual(e_local.name, "hero_ref.png")

        with tempfile.TemporaryDirectory() as td, patch(
            "src.yt_studio.visual_generator._try_cloud_ai_frame", return_value=False
        ) as cloud_mock:
            generate_story_frames(beats, Path(td) / "refcheck", width=1080, height=1920)
            passed_refs = cloud_mock.call_args.kwargs.get("ref_images")
            self.assertTrue(passed_refs and passed_refs[0].name == "hero_ref.png")

            with patch.dict(os.environ, {"REQUIRE_AI_VISUALS": "1"}, clear=False):
                with self.assertRaises(RuntimeError):
                    generate_story_frames(beats, Path(td) / "strictcheck", width=1080, height=1920)

    def test_auto_sequel_pronunciation_and_momentum(self):
        from unittest.mock import patch
        from src.yt_studio.audio_engine import _normalize_vo_for_hindi_tts
        from src.yt_studio.story_engine import select_next_story_plan

        # 1. Momentum triggers cleanly even on a 3-video channel with one viral hit
        vids_3 = [
            {"id": "v1", "title": "Monsoon Hostel Lockdown", "views": 4},
            {"id": "v2", "title": "Gate 1984 Mystery", "views": 107},
            {"id": "v3", "title": "1:18 AM Chakwa Bypass: Ek Hi Tapri 3 Baar Kyun Aayi?", "views": 1237},
        ]
        mom_3 = evaluate_viral_momentum(vids_3, min_multiple=2.0)
        self.assertFalse(mom_3["trigger_followup"])
        self.assertEqual(mom_3["viral_hits"][0]["video_id"], "v3")

        # 2. Expanded Hindi/Hinglish pronunciation normalization + typo cleanup
        spoken = _normalize_vo_for_hindi_tts("Hydro dam ke turbine intercom par 20% battery aur judeote dekh kar akkele bhaago")
        for expected in ("हाइड्रो", "डैम", "टर्बाइन", "इंटरकॉम", "20 परसेंट", "बैटरी", "जूते", "अकेले"):
            self.assertIn(expected, spoken)

        # Legacy channel-wide momentum and a question on an unidentified video cannot trigger a sequel.
        with patch("src.yt_studio.story_engine._load_studio_intelligence", return_value={
            "insights": {"best_video": vids_3[-1], "momentum": mom_3, "top_viewer_questions": ["Part 2 please"]},
        }):
            self.assertEqual(select_next_story_plan()["mode"], "trend_grounded_new")

    def test_daily_cloud_schedule_dedup_guard(self):
        from src.yt_studio.best_time import mark_daily_cloud_published, should_skip_daily_schedule

        now = datetime(2026, 12, 4, 12, 43, tzinfo=timezone.utc)  # 18:13 IST on 2026-12-04
        with tempfile.TemporaryDirectory() as td:
            adir = Path(td)
            skip0, _ = should_skip_daily_schedule("schedule", adir, now_utc=now)
            self.assertFalse(skip0)

            marked = mark_daily_cloud_published(adir, now_utc=now)
            self.assertEqual(marked, "2026-12-04")

            skip1, reason1 = should_skip_daily_schedule("schedule", adir, now_utc=now)
            self.assertTrue(skip1)
            self.assertIn("2026-12-04", reason1)

            # The Cloudflare cron sends workflow_dispatch with scheduled mode.
            skip_dispatch, _ = should_skip_daily_schedule("workflow_dispatch", adir, now_utc=now)
            self.assertTrue(skip_dispatch)
            preview, _ = should_skip_daily_schedule("workflow_dispatch", adir, now_utc=now, publish_mode="dry-run")
            self.assertFalse(preview)

            # Next day IST does not skip
            tomorrow = datetime(2026, 12, 5, 12, 17, tzinfo=timezone.utc)
            skip_next, _ = should_skip_daily_schedule("schedule", adir, now_utc=tomorrow)
            self.assertFalse(skip_next)

    def test_preview_never_blocks_todays_cloudflare_run(self):
        from src.yt_studio.best_time import should_skip_daily_schedule

        now = datetime(2026, 12, 12, 14, 20, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as td, patch("src.yt_studio.best_time.urlopen") as fetch:
            def check(title):
                run = {"id": 1, "head_branch": "main", "created_at": "2026-12-11T19:00:00Z",
                       "display_title": title, "conclusion": "success"}
                fetch.return_value.__enter__.return_value.read.return_value = json.dumps({"workflow_runs": [run]}).encode()
                return should_skip_daily_schedule("workflow_dispatch", Path(td), repo="test/test",
                                                 current_run_id="2", gh_token="test", now_utc=now)[0]

            self.assertFalse(check("Preview only"))
            self.assertTrue(check("Daily publish"))

    def test_hinglish_social_descriptions_and_series_recap_continuity(self):
        import re
        from src.yt_studio.story_engine import save_series_state
        from src.yt_studio.team_runner import _build_seo_package, _build_social_packages, _ensure_hinglish_text
        from src.yt_studio.config import load_config

        hing = _ensure_hinglish_text("रात के दो बजे दरवाज़ा मत खोलना")
        self.assertFalse(bool(re.search(r"[\u0900-\u097F]", hing)))
        self.assertIn("dar", hing.lower())

        pkg = {
            "id": "chhat-tanki-rule-part-1",
            "part": 1,
            "genre": "rules_horror",
            "format": "short",
            "winning_package": {"title": "01:15 AM Chhat Ki Tanki Rule | P1", "thumb": "MAT MUDNA"},
            "winning_hook": {"hook": "रात के एक बजे छत पर माँ की आवाज़ आई"},
            "next_part_hook": "नीचे कमरे में माँ सो रही थीं — फिर ऊपर किसने बुलाया?",
            "beats": [{"subtitle": "Chhat par ulte joote?"}],
        }
        seo = _build_seo_package(pkg, None)
        social = _build_social_packages(pkg, seo, load_config())
        self.assertFalse(bool(re.search(r"[\u0900-\u097F]", seo["description"])))
        self.assertFalse(bool(re.search(r"[\u0900-\u097F]", social["instagram"]["caption"])))
        self.assertFalse(bool(re.search(r"[\u0900-\u097F]", social["facebook"]["caption"])))

        with tempfile.TemporaryDirectory() as td:
            from unittest.mock import patch
            root = Path(td)
            story = {
                "id": "chhat-tanki-rule-part-1",
                "belief": "Raat 1 baje chhat par naam sunne par mudna mat",
                "domestic_reference": "Maa ka room aur chhat ki tanki",
                "prohibition": "Motor band kiye bina peeche mat dekhna",
                "setting": "Middle-class 3-floor home staircase at 01:15 AM",
                "next_part_hook": "Darwaze par ulte joote — Part 2!",
                "open_mysteries": ["Maa room mein hain toh chhat par kaun tha?"],
                "beats": [{"subtitle": "Ulte joote chaukhat par"}, {"subtitle": "Piche se maa ki awaz"}],
            }
            with patch("src.yt_studio.story_engine.ROOT_DIR", root):
                save_series_state("chhat-tanki-rule", story, pkg)
                st = json.loads((root / "output" / "series" / "chhat-tanki-rule" / "series_state.json").read_text(encoding="utf-8"))
                self.assertEqual(st["story_bible"]["prohibition"], "Motor band kiye bina peeche mat dekhna")
                self.assertIn("Ulte joote", st["episodes"][0]["beat_recap"])
                self.assertFalse(st["completed"])

        from src.yt_studio.audio_engine import _normalize_vo_for_hindi_tts
        fluent = _normalize_vo_for_hindi_tts("raat ke do baje kitchen ki meja par chai thandi ho gayi")
        self.assertIn("रात", fluent)
        self.assertIn("किचन", fluent)
        self.assertIn("मेज़", fluent)
        self.assertIn("चाय", fluent)
        self.assertTrue(fluent.endswith("।"))

    def test_multi_scene_cast_diversity_and_channel_search_seo(self):
        from unittest.mock import MagicMock, patch
        from src.yt_studio.visual_generator import (
            _build_scene_prompt,
            _infer_beat_cast_and_shot,
            _select_beat_character_refs,
        )
        from src.yt_studio.viral_scout import infer_subgenre
        from src.yt_studio.team_runner import _build_seo_package
        from src.yt_studio.youtube_api import optimize_channel_search_seo

        # Always keep hero_ref.png as the sole visual reference file
        refs, hero = _select_beat_character_refs({"scene": "peepal_chudail", "cast": "other_character"})
        self.assertTrue(hero is not None and hero.name == "hero_ref.png")
        self.assertEqual(len(refs), 1)

        # Cast diversity: hero vs Dadi/Chudail other_character vs scene_only
        cast_dadi, shot_dadi = _infer_beat_cast_and_shot(
            {"scene": "village_dadi_room", "prompt": "elderly grandmother dadi warning at lantern cot"}, idx=0
        )
        cast_well, shot_well = _infer_beat_cast_and_shot(
            {"scene": "village_well_kuan", "prompt": "empty ancient stone well under moonlight mist, no people"}, idx=1
        )
        cast_hero, shot_hero = _infer_beat_cast_and_shot(
            {"scene": "mountain_fog_trail", "prompt": "scared cartoon boy shining torch on foggy cliff trail"}, idx=2
        )
        self.assertEqual(cast_dadi, "other_character")
        self.assertEqual(cast_well, "scene_only")
        self.assertEqual(cast_hero, "hero")
        self.assertNotEqual(shot_dadi, shot_well)

        dadi_prompt = _build_scene_prompt({"scene": "village_dadi_room", "prompt": "elderly dadi warning with lantern"}, idx=0)
        self.assertNotIn("orange knit beanie", dadi_prompt.lower())
        self.assertIn("not the orange-beanie boy", dadi_prompt.lower())

        # Subgenre classification for Indian folklore & haunted job rules
        self.assertEqual(infer_subgenre("Rahasyami Kuan Aur Gaon Ki Chudail"), "village_folklore_prohibition")
        self.assertEqual(infer_subgenre("Haunted Pine Forest Night Ranger Job Rules"), "haunted_job_rules")

        # Video + Channel SEO verification for @latenight_scares
        pkg = {
            "id": "rahasyami-kuan-chudail-part-1",
            "part": 1,
            "genre": "village_folklore_prohibition",
            "format": "short",
            "winning_package": {"title": "Gaon Ka Rahasyami Kuan | Part 1", "thumb": "JHANKNA MAT"},
            "winning_hook": {"hook": "Dadi ne kaha tha amavasya par kuan mein mat jhankna"},
        }
        seo = _build_seo_package(pkg, None)
        self.assertIn("@latenight_scares", seo["description"].lower())
        self.assertIn("@latenight_scares", [t.lower() for t in seo["tags"]])
        self.assertIn("lateNight scares".lower(), [t.lower() for t in seo["tags"]])

        mock_yt = MagicMock()
        mock_yt.channels.return_value.list.return_value.execute.return_value = {
            "items": [
                {
                    "id": "UC_TEST",
                    "snippet": {"description": "Original horror stories"},
                    "brandingSettings": {"channel": {"description": "Original horror stories", "keywords": "horror"}},
                }
            ]
        }
        mock_yt.channels.return_value.update.return_value.execute.return_value = {
            "brandingSettings": {"channel": {"country": "IN", "keywords": '"LateNight Scares" @latenight_scares', "description": "updated @latenight_scares"}}
        }
        with patch("src.yt_studio.youtube_api.has_oauth_credentials", return_value=True), patch(
            "src.yt_studio.youtube_api.get_youtube_service", return_value=mock_yt
        ):
            res = optimize_channel_search_seo()
            self.assertTrue(res["updated"])
            self.assertEqual(res["country"], "IN")
            upd_kwargs = mock_yt.channels.return_value.update.call_args.kwargs
            body_ch = upd_kwargs["body"]["brandingSettings"]["channel"]
            self.assertIn("@latenight_scares", body_ch["keywords"])
            self.assertIn('"LateNight Scares"', body_ch["keywords"])
            self.assertEqual(body_ch["country"], "IN")

    def test_retired_chakwa_exclusion_and_fb_schedule_fallback(self):
        from unittest.mock import MagicMock, patch
        from src.yt_studio.meta_api import upload_facebook_reel
        from src.yt_studio.story_engine import generate_story_package, select_next_story_plan

        # Never pick Chakwa Part 2 / Gate 1984 in offline fallback when series_id is unset
        for sd in range(10):
            pkg = generate_story_package(fmt="short", seed=sd, use_llm=False)
            self.assertNotIn("chakwa", pkg["id"])
            self.assertNotIn("1984", pkg["topic"].lower())

        # select_next_story_plan skips retired Chakwa when Part 2 / 1984 is already published
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "output" / "series" / "midnight-chakwa-bypass").mkdir(parents=True)
            (root / "output" / "series" / "midnight-chakwa-bypass" / "series_state.json").write_text(
                json.dumps({
                    "series_id": "midnight-chakwa-bypass",
                    "genre": "wilderness_survival",
                    "latest_part": 1,
                    "last_cliffhanger": "Gate 1984",
                    "episodes": [{"part": 1, "title": "1:18 AM Chakwa Bypass"}],
                }),
                encoding="utf-8",
            )
            (root / "output" / "analytics").mkdir(parents=True)
            (root / "output" / "analytics" / "channel_insights.json").write_text(
                json.dumps({
                    "best_video": {"id": "v3", "title": "1:18 AM Chakwa Bypass", "views": 1237},
                    "top_videos": [
                        {"id": "v3", "title": "1:18 AM Chakwa Bypass", "views": 1237},
                        {"id": "v4", "title": "Gate 1984 Chakwa Part 2", "views": 400},
                    ],
                }),
                encoding="utf-8",
            )
            with patch("src.yt_studio.story_engine.ROOT_DIR", root):
                plan = select_next_story_plan(fmt="short")
                self.assertNotEqual(plan.get("series_id"), "midnight-chakwa-bypass")

        # A rejected Facebook schedule must not silently make the Reel public.
        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "reel.mp4"
            mp4.write_bytes(b"00" * 64)
            r_start = MagicMock(ok=True, status_code=200)
            r_start.json.return_value = {"video_id": "fb_123", "upload_url": "https://rupload.facebook.com/test"}
            r_up = MagicMock(ok=True, status_code=200)
            r_fin_bad = MagicMock(ok=False, status_code=400, text="Invalid scheduled_publish_time")
            with patch.dict(
                "os.environ",
                {"META_ACCESS_TOKEN": "tok", "META_FB_PAGE_ID": "page123", "META_IG_USER_ID": "ig123"},
            ), patch("src.yt_studio.meta_api.requests.post", side_effect=[r_start, r_up, r_fin_bad]) as post_mock:
                with self.assertRaisesRegex(RuntimeError, "was not published immediately"):
                    upload_facebook_reel(mp4, "Test caption", publish_at_unix=1800000000, mode="scheduled")
                self.assertEqual(post_mock.call_count, 3)

    def test_pose_rotation_horror_sfx_and_fb_page_id_resolution(self):
        from unittest.mock import MagicMock, patch
        from src.yt_studio import meta_api
        from src.yt_studio.sfx_synth import ensure_sfx_pack
        from src.yt_studio.visual_generator import _build_scene_prompt, _extract_character_cast_hints

        b0 = {"scene": "village_well_kuan", "cast": "hero", "subtitle": "Kuan ke paas gaye", "protagonist": {"pose": "leaning_over", "expr": "suspicious"}}
        b1 = {"scene": "village_well_kuan", "cast": "hero", "subtitle": "Achanak haath nikla!", "jumpscare": True, "protagonist": {"pose": "screaming_closeup", "expr": "screaming"}}
        b_cast = {"scene": "mountain_road", "cast": "other_character", "characters": ["station_master", "chudail"], "prompt": "old railway station master warning friend before white ghost chudail appears"}
        hints = _extract_character_cast_hints(b_cast)
        self.assertIn("navy station cap", hints.lower())
        self.assertIn("tattered old saree", hints.lower())
        self.assertIn("cast designs", _build_scene_prompt(b_cast, idx=2).lower())

        from PIL import Image

        # Cloudflare backup account failover when primary hits 429
        from src.yt_studio.config import ROOT_DIR
        from src.yt_studio.visual_generator import _try_cloudflare_flux_frame
        import base64, io
        buf = io.BytesIO()
        Image.new("RGB", (384, 672), (20, 40, 60)).save(buf, format="JPEG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        r_429 = MagicMock(status_code=429, text='{"errors":[{"code":4006}]}')
        r_ok = MagicMock(status_code=200)
        r_ok.json.return_value = {"result": {"image": b64}}
        _try_cloudflare_flux_frame._disabled = False
        _try_cloudflare_flux_frame._disabled_accts = set()
        _try_cloudflare_flux_frame._resolved_account_id = ""
        with tempfile.TemporaryDirectory() as td, patch.dict(
            "os.environ",
            {
                "CLOUDFLARE_ACCOUNT_ID": "00000000000000000000000000000001",
                "CLOUDFLARE_API_TOKEN": "tok1_abc",
                "CLOUDFLARE_BACKUP_ACCOUNT_ID": "00000000000000000000000000000002",
                "CLOUDFLARE_BACKUP_API_TOKEN": "tok2_def",
            },
        ), patch("src.yt_studio.visual_generator.requests.post", side_effect=[r_429, r_ok]) as cf_post:
            out_failover = Path(td) / "backup.png"
            self.assertTrue(_try_cloudflare_flux_frame("well scene", out_failover, 540, 960, ref_images=[ROOT_DIR / "config" / "hero_ref.png"]))
            self.assertIn("00000000000000000000000000000002", cf_post.call_args_list[1].args[0])
        from src.yt_studio.visual_generator import _cloudflare_credential_pairs
        with patch.dict(
            "os.environ",
            {
                "CLOUDFLARE_ACCOUNT_ID_4": "00000000000000000000000000000004",
                "CLOUDFLARE_API_TOKEN_4": "tok4_xyz",
            },
            clear=True,
        ):
            self.assertEqual(_cloudflare_credential_pairs(), [("00000000000000000000000000000004", "tok4_xyz")])
        p0 = _build_scene_prompt(b0, idx=0)
        p1 = _build_scene_prompt(b1, idx=1)
        self.assertIn("leaning", p0.lower())
        self.assertIn("screaming", p1.lower())
        self.assertIn("jumpscare horror shock", p1.lower())
        self.assertNotEqual(p0, p1)

        with tempfile.TemporaryDirectory() as td:
            pack = ensure_sfx_pack(Path(td), drone_duration=2.0)
            self.assertIn("creak", pack)
            self.assertIn("shriek", pack)
            self.assertTrue(pack["creak"].exists())
            self.assertTrue(pack["shriek"].exists())

        mock_me = MagicMock(ok=True)
        mock_me.json.return_value = {"id": "346716281860917", "category": "Entertainment Website"}
        meta_api._RESOLVED_FB_PAGE_ID = None
        try:
            with patch.dict("os.environ", {"META_ACCESS_TOKEN": "EAB_long_page_token_string_123456", "META_FB_PAGE_ID": ""}, clear=False), patch(
                "src.yt_studio.meta_api.requests.get", return_value=mock_me
            ):
                ok_fb, missing = meta_api.has_meta_credentials("facebook")
                self.assertTrue(ok_fb)
                self.assertEqual(missing, [])
                self.assertEqual(meta_api._meta_creds()["fb_page_id"], "346716281860917")
        finally:
            meta_api._RESOLVED_FB_PAGE_ID = None

    def test_folklore_and_viral_research_topic_synthesis(self):
        from unittest.mock import patch
        from src.yt_studio.story_engine import _pick_daily_grounded_topic
        from src.yt_studio.viral_scout import analyze_viral_playbook, infer_subgenre

        self.assertEqual(infer_subgenre("Begunkodor Closed Station Sacchi Ghatna"), "true_incident_horror")
        playbook = analyze_viral_playbook(
            rows=[
                {"channel": "KhooniMondayStyle", "title": "1989 Haunted Station True Incident Hindi", "views": 850000, "url": "https://yt.example/1"},
                {"channel": "SkullTownStyle", "title": "Haunted Pine Forest Night Shift Rules", "views": 420000, "url": "https://yt.example/2"},
            ],
            ranked={"outliers": []},
        )
        pool = playbook.get("researched_topic_pool") or []
        self.assertTrue(any(p["source"] == "live_yt_research" for p in pool))
        fiction = [p for p in pool if p["source"] == "fictional_folklore_inspiration"]
        self.assertTrue(any(p["genre"] == "true_incident_horror" for p in fiction))
        self.assertTrue(all("fiction" in p["topic"].lower() for p in fiction))
        self.assertFalse(any(p["source"] == "real_life_witness_research" for p in pool))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "output" / "analytics").mkdir(parents=True)
            with patch("src.yt_studio.story_engine.ROOT_DIR", root):
                g1, t1 = _pick_daily_grounded_topic(playbook=playbook)
                g2, t2 = _pick_daily_grounded_topic(playbook=playbook)
                self.assertNotEqual(t1, t2)
                self.assertIn(g1, ("true_incident_horror", "haunted_job_rules", "village_folklore_prohibition", "zombie_survival", "locked_building_entity"))
                self.assertTrue(bool(g2))

    def test_hinglish_priority_and_pinned_comment_engagement(self):
        from unittest.mock import MagicMock, patch
        from src.yt_studio import editorial, story_engine, team_runner, youtube_api

        # Hinglish pitches always outrank pure-English pitches in editorial.rank_briefs
        en_row = dict(
            id="research-lab-trap",
            name="Research Institute Trap",
            genre="locked_building_entity",
            hook="You are locked inside the basement floor with three doors.",
            cover="NIGHTMARE",
            cast="Scientist",
            rule="Never open door three",
            stakes="escape",
            outline=["Someone locks the empty hallway behind him after midnight."],
        )
        hi_row = dict(
            en_row,
            id="raat-ka-kuan",
            name="Raat Ka Rahasyami Kuan",
            hook="Aaj tum us kuan ke paas akele kyun khade ho?",
            cover="MAT JHAANKNA",
        )
        ranked = editorial.rank_briefs([en_row, hi_row], {"insights": {}, "playbook": {}}, False)
        self.assertEqual([b["id"] for b in ranked], ["raat-ka-kuan", "research-lab-trap"])

        # Hinglish titles & hooks beat English candidates in story_engine, and comment_question flows to SEO/Reels
        brief = dict(hi_row)
        mock_story = {
            "id": "raat-ka-kuan",
            "genre": "village_folklore_prohibition",
            "topic": "Raat Ka Rahasyami Kuan",
            "belief": "Village belief",
            "domestic_reference": "Courtyard well",
            "prohibition": "Do not look in after 11 PM",
            "setting": "Dark courtyard",
            "comment_question": "Aap kya karte: 1 (Ghar bhaagte) ya 2 (Kuan mein jhaankte)? Vote karo!",
            "hooks": [
                "You are locked near a haunted well with 30 seconds left.",
                "Raat 11 baje tumhare ghar ke kuan se kisi ne tumhara naam kyun pukara?",
            ],
            "titles": [
                ["The Haunted Courtyard Well", "NIGHTMARE"],
                ["Raat 11 Baje Kuan Ka Raaz", "MAT JHAANKNA"],
            ],
            "beats": [{"vo": "शब्द " * 11, "subtitle": "Raat gyarah baje aawaz aayi"} for _ in range(12)],
        }
        with patch.object(story_engine, "_gemini_story", return_value=mock_story):
            pkg = story_engine.generate_story_package(brief=brief, use_llm=True)
        self.assertEqual(pkg["winning_package"]["title"], "Raat 11 Baje Kuan Ka Raaz")
        self.assertEqual(pkg["winning_hook"]["hook"], mock_story["hooks"][1])

        seo = team_runner._build_seo_package(pkg, None)
        social = team_runner._build_social_packages(pkg, seo, team_runner.load_config())
        self.assertEqual(seo["pinned_comment_question"], mock_story["comment_question"])
        self.assertIn(mock_story["comment_question"], seo["description"])
        self.assertIn(mock_story["comment_question"], social["instagram"]["caption"])

        # First engagement comment posts cleanly via YouTube commentThreads.insert
        yt_mock = MagicMock()
        yt_mock.commentThreads.return_value.insert.return_value.execute.return_value = {
            "id": "th_1",
            "snippet": {"topLevelComment": {"id": "cm_top_1"}},
        }
        with patch.object(youtube_api, "has_oauth_credentials", return_value=(True, None, None)), patch.object(
            youtube_api, "get_youtube_service", return_value=yt_mock
        ):
            posted = youtube_api.post_first_comment("vid_123", mock_story["comment_question"])
        self.assertTrue(posted["posted"])
        self.assertEqual(posted["comment_id"], "cm_top_1")
        body = yt_mock.commentThreads.return_value.insert.call_args.kwargs["body"]
        self.assertEqual(body["snippet"]["videoId"], "vid_123")
        self.assertEqual(body["snippet"]["topLevelComment"]["snippet"]["textOriginal"], mock_story["comment_question"])

    def test_trending_topic_scouting_and_similar_original_rule(self):
        from datetime import date, datetime, timezone
        from unittest.mock import patch
        from src.yt_studio import editorial, viral_scout

        today_ymd = datetime.now(timezone.utc).strftime("%Y%m%d")
        pb = viral_scout.analyze_viral_playbook(
            rows=[
                {"channel": "TrendCh", "title": "Raat Ko Peepal Ke Neeche Kyun Mat Jaana", "views": 950000, "upload_date": today_ymd, "url": "https://yt/recent"},
                {"channel": "OldCh", "title": "Purani Haveli Ka Raaz", "views": 1200000, "upload_date": "20200101", "url": "https://yt/old"},
            ],
            ranked={"outliers": []},
        )
        self.assertTrue(pb.get("recent_trending_topics"))
        self.assertEqual(pb["recent_trending_topics"][0]["title"], "Raat Ko Peepal Ke Neeche Kyun Mat Jaana")

        captured_prompt = {}

        def fake_pitch(prompt):
            captured_prompt["text"] = prompt
            return [
                {
                    "id": "peepal-gali-chor",
                    "name": "Gali Ka Peepal Kyun Kaampa?",
                    "genre": "village_folklore_prohibition",
                    "hook": "Raat 1 baje tumne peepal ke neeche chappal kyun chhodi?",
                    "cover": "MAT MUDNA",
                    "cast": "Arjun",
                    "rule": "Never pick dropped slippers after 1 AM",
                    "stakes": "safety",
                    "outline": ["Arjun steps under the courtyard tree to grab his sister's shoe at midnight."],
                }
            ]

        with patch.object(editorial, "_pitch_candidates", side_effect=fake_pitch):
            brief, part = editorial.choose_brief(date(2026, 12, 23), {"insights": {}, "playbook": pb})
        self.assertEqual(brief["id"], "peepal-gali-chor")
        self.assertEqual(part, 1)
        self.assertIn("Raat Ko Peepal Ke Neeche Kyun Mat Jaana", captured_prompt["text"])
        self.assertIn("Pre-Existing Belief", captured_prompt["text"])
        self.assertIn("Domestic Reference", captured_prompt["text"])
        self.assertIn("Prohibition", captured_prompt["text"])
        self.assertIn("NEVER copy", captured_prompt["text"])

    def test_viral_series_scouting_and_binge_cliffhanger_rules(self):
        from datetime import date, datetime, timezone
        from unittest.mock import patch
        from src.yt_studio import editorial, viral_scout

        today_ymd = datetime.now(timezone.utc).strftime("%Y%m%d")
        pb = viral_scout.analyze_viral_playbook(
            rows=[
                {"channel": "StandaloneCh", "title": "Raat Ka Akela Guard", "views": 950000, "upload_date": today_ymd, "url": "https://yt/s1"},
                {"channel": "SeriesCh", "title": "Haunted Hostel Floor 4 Part 1 | Night Shift", "views": 1800000, "upload_date": today_ymd, "url": "https://yt/ser1"},
            ],
            ranked={"outliers": []},
        )
        self.assertTrue(pb.get("recent_series_trends"))
        self.assertEqual(pb["recent_series_trends"][0]["title"], "Haunted Hostel Floor 4 Part 1 | Night Shift")
        self.assertTrue(viral_scout.is_series_title("Zombie Mela Part 2"))
        self.assertFalse(viral_scout.is_series_title("Raat Ka Akela Guard"))

        captured = {}

        def fake_series_pitch(prompt):
            captured["prompt"] = prompt
            return [
                {
                    "id": "hostel-ward-4",
                    "name": "Hostel Ki 4th Manzil",
                    "genre": "haunted_job_rules",
                    "hook": "Raat 12 baje tumhare hostel corridor mein 40 second kyun ruke?",
                    "cover": "MAT KHOLNA",
                    "cast": "Kabir",
                    "rule": "Never open Room 404 after midnight bell",
                    "stakes": "brother inside",
                    "outline": [
                        "Kabir checks Room 404 for his brother and freezes as the peephole eye blinks back.",
                        "Unlocking the corridor reveals the warden wearing his brother's ID badge under emergency strobe.",
                        "Using the fire logbook clue from Part 1 exposes the real intruder and frees both brothers.",
                    ],
                }
            ]

        # Postponed series test: verify series scouting when SERIES_DAYS includes Tuesday
        with patch.object(editorial, "SERIES_DAYS", {1}), patch.object(
            editorial, "history", return_value=[]
        ), patch.object(editorial, "_pitch_candidates", side_effect=fake_series_pitch):
            brief, part = editorial.choose_brief(date(2026, 12, 22), {"insights": {}, "playbook": pb})
        self.assertEqual(brief["id"], "hostel-ward-4")
        self.assertEqual(part, 1)
        self.assertIn("SERIES BINGE-THRILLER RULE", captured["prompt"])
        self.assertIn("Haunted Hostel Floor 4 Part 1 | Night Shift", captured["prompt"])
        self.assertIn("IMPOSSIBLE not to watch Part 2 & Part 3", captured["prompt"])

    def test_kinetic_word_captions_and_eased_motion(self):
        import numpy as np
        from src.yt_studio.visual_generator import SceneAnimationRenderer

        renderer = SceneAnimationRenderer(360, 640)
        base = np.full((640, 360, 3), 40, dtype=np.uint8)
        base[120:280, 90:270] = (90, 120, 160)
        beat = {"scene": "haunted_mall", "camera": "hold", "hud": {"clock": "02:14"}}
        f_start = renderer.render_ai_frame(base, beat, t_norm=0.05, subtitle="Raat ko peeche mat mudna", beat_idx=0)
        f_end = renderer.render_ai_frame(base, beat, t_norm=0.90, subtitle="Raat ko peeche mat mudna", beat_idx=0)
        self.assertEqual(f_start.shape, (640, 360, 3))
        self.assertEqual(f_end.shape, (640, 360, 3))
        # Safe-zone caption highlight shifts above bottom YouTube Shorts overlay & Beat 0 zooms dynamically
        self.assertFalse(np.array_equal(f_start[380:520, :], f_end[380:520, :]))
        self.assertFalse(np.array_equal(f_start[100:300, :], f_end[100:300, :]))

    def test_winner_trait_ranking_and_zero_comment_seeder(self):
        from unittest.mock import patch
        from src.yt_studio import channel_monitor, editorial

        plain_row = dict(
            id="raat-ka-rasta",
            name="Raat Ka Sannata",
            genre="village_folklore_prohibition",
            hook="Raat 2 baje tumhare ghar ke bahar dastak kisne di?",
            cover="MAT KHOLNA",
            cast="Ravi",
            rule="Never open after 2 AM",
            stakes="family",
            outline=["Ravi hears a knock at the courtyard door after midnight."],
        )
        winner_row = dict(plain_row, id="bypass-118", name="1:18 AM Kuan Kyun Mila?")
        ranked = editorial.rank_briefs([plain_row, winner_row], {"insights": {}, "playbook": {}}, False)
        self.assertEqual(ranked[0]["id"], "bypass-118")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "output" / "analytics").mkdir(parents=True)
            fake_vids = [
                {"id": "v_zero", "title": "1:18 AM Chakwa Bypass: Ek Hi Tapri 3 Baar Kyun Aayi?", "views": 1264, "likes": 43, "comments": 0, "duration_sec": 107, "format": "short"},
                {"id": "v_has", "title": "Gate 1984 Ke Peeche Do Bike Aur Do Chai Kyun Thi?", "views": 156, "likes": 10, "comments": 2, "duration_sec": 84, "format": "short"},
            ]
            with patch("src.yt_studio.channel_monitor.load_config", return_value={"channel": {"name": "LateNight Scares"}, "paths": {"analytics_dir": str(root / "output" / "analytics")}}), patch(
                "src.yt_studio.channel_monitor.has_oauth_credentials", return_value=(True, None, None)
            ), patch("src.yt_studio.channel_monitor.fetch_recent_channel_videos", return_value=fake_vids), patch(
                "src.yt_studio.channel_monitor.fetch_channel_comment_threads", return_value=[]
            ), patch("src.yt_studio.channel_monitor.optimize_channel_search_seo", return_value={"updated": True}), patch(
                "src.yt_studio.meta_api.monitor_meta_social", return_value={"status": "ok"}
            ), patch(
                "src.yt_studio.channel_monitor.post_first_comment", return_value={"posted": True, "comment_id": "c1"}
            ) as seed_mock:
                channel_monitor.run_channel_monitor(auto_reply=True, refresh_calendar=False)
            self.assertEqual(seed_mock.call_count, 1)
            self.assertEqual(seed_mock.call_args.args[0], "v_zero")

    def test_indian_horror_mystery_genre_priority(self):
        from src.yt_studio import editorial

        zombie_row = dict(
            id="zombie-station-9",
            name="Raat 2 Baje Station Kyun Ruka?",
            genre="zombie_survival",
            hook="Raat 2 baje tumhare station par sab log pathar jaise kyun khade the?",
            cover="BHAAG JAO",
            cast="Ravi",
            rule="Never step onto platform 2 after 2 AM",
            stakes="survival",
            outline=["Ravi sees commuters freeze on platform 2 after 2 AM."],
        )
        indian_mystery_row = dict(
            zombie_row,
            id="gaon-chhat-9",
            genre="village_folklore_prohibition",
            name="Raat 2 Baje Chhat Pe Kaun?",
        )
        ranked = editorial.rank_briefs([zombie_row, indian_mystery_row], {"insights": {}, "playbook": {}}, False)
        self.assertEqual(ranked[0]["id"], "gaon-chhat-9")
        self.assertGreater(ranked[0]["score"], ranked[1]["score"])

    def test_standalone_indian_haunted_places_and_postponed_series(self):
        from datetime import date
        from unittest.mock import patch
        from src.yt_studio import editorial

        self.assertEqual(editorial.SERIES_DAYS, set())
        captured = {}

        def fake_standalone_pitch(prompt):
            captured["prompt"] = prompt
            return [
                {
                    "id": "bhangarh-6pm-incident",
                    "name": "Bhangarh 6:15 PM Kyun Band?",
                    "genre": "true_incident_horror",
                    "hook": "Suraj dhalne ke baad Bhangarh Fort mein 100 saal purana shraap aaj bhi kyun kaam karta hai?",
                    "cover": "SURYA AST",
                    "cast": "Aarav",
                    "rule": "Never stay inside Bhangarh Fort after sunset",
                    "stakes": "stuck behind locked gate",
                    "outline": [
                        "Backstory of Bhangarh's 17th-century curse transitions into Aarav getting trapped after 6:15 PM and hearing his mother's voice from an empty stone balcony.",
                    ],
                }
            ]

        with patch.object(editorial, "_pitch_candidates", side_effect=fake_standalone_pitch):
            brief, part = editorial.choose_brief(date(2026, 12, 22), {"insights": {}, "playbook": {}})
        self.assertEqual(brief["id"], "bhangarh-6pm-incident")
        self.assertEqual(part, 1)
        self.assertIn("Offer three standalones.", captured["prompt"])
        self.assertIn("MANDATORY HIGH-RETENTION THRILLER ARC", captured["prompt"])

    def test_hyperframes_project_builder_and_safe_flash(self):
        from PIL import Image
        from src.yt_studio.hyperframes_renderer import build_hyperframes_project, extract_whisper_word_timestamps

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = root / "master.wav"
            audio.write_bytes(b"RIFF" + b"\x00" * 40)
            frame = root / "beat_00_ai.png"
            Image.new("RGB", (108, 192), (10, 15, 25)).save(frame)
            beats = [{"vo": "भानगढ़ किले में रात को मत जाना।", "subtitle": "Bhangarh mein raat ko mat jaana.", "camera": "shake"}]
            timings = [{"index": 0, "start": 0.0, "speech_end": 2.4, "end": 2.6, "vo": beats[0]["vo"], "jumpscare": True}]
            with patch.dict(os.environ, {}, clear=True):
                caps = extract_whisper_word_timestamps(audio, beats, timings)
            self.assertEqual(len(caps), 6)
            index_html = build_hyperframes_project(
                project_dir=root / "hf",
                beats=beats,
                beat_timings=timings,
                master_audio=audio,
                frame_paths=[frame],
                captions=caps,
            )
            html_text = index_html.read_text(encoding="utf-8")
            self.assertIn('window.__timelines["main"] = tl;', html_text)
            self.assertIn("immediateRender: false", html_text)
            self.assertIn("Bhangarh", html_text)

    def test_elevenlabs_backup_key_failover(self):
        from unittest.mock import MagicMock, patch
        from src.yt_studio import audio_engine

        audio_engine._elevenlabs_beat._disabled_keys = set()
        calls = []

        def fake_post(url, headers=None, json=None, timeout=60):
            key = headers["xi-api-key"]
            calls.append(key)
            resp = MagicMock()
            if key == "el_key_1":
                resp.status_code = 402
                resp.text = '{"detail":"quota_exceeded"}'
            else:
                resp.status_code = 200
                resp.content = b"ID3-audio-bytes"
            return resp

        with tempfile.TemporaryDirectory() as td:
            out_mp3 = Path(td) / "beat.mp3"
            with patch.dict(
                os.environ,
                {"ELEVENLABS_API_KEY": "el_key_1", "ELEVENLABS_API_KEY_2": "el_key_2"},
                clear=False,
            ), patch("requests.post", side_effect=fake_post):
                ok = audio_engine._elevenlabs_beat("नमस्ते", out_mp3, "el_key_1", "Aano0MRpH01ekWzUtv60")
            self.assertTrue(ok)
            self.assertEqual(calls, ["el_key_1", "el_key_2"])
            self.assertEqual(out_mp3.read_bytes(), b"ID3-audio-bytes")

            # Free-tier library voice restriction falls back to premade deep voice on same key
            audio_engine._elevenlabs_beat._disabled_keys = set()
            vids_called = []

            def fake_lib_post(url, headers=None, json=None, timeout=60):
                vids_called.append(url.rsplit("/", 1)[-1])
                resp = MagicMock()
                if "Aano0MRpH01ekWzUtv60" in url:
                    resp.status_code = 402
                    resp.text = '{"detail":"Free users cannot use library voices via the API. Please upgrade"}'
                else:
                    resp.status_code = 200
                    resp.content = b"ID3-premade"
                return resp

            with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "el_key_1"}, clear=False), patch(
                "requests.post", side_effect=fake_lib_post
            ):
                ok2 = audio_engine._elevenlabs_beat("नमस्ते", out_mp3, "el_key_1", "Aano0MRpH01ekWzUtv60")
            self.assertTrue(ok2)
            self.assertEqual(vids_called, ["Aano0MRpH01ekWzUtv60", "N2lVS1w4EtoT3dr4eOWO"])

    def test_sarvam_backup_key_failover(self):
        import base64
        from unittest.mock import MagicMock, patch
        from src.yt_studio import audio_engine

        audio_engine._sarvam_beat._disabled_keys = set()
        audio_engine._sarvam_beat._resolved_combo = None
        calls = []

        def fake_sarvam_post(url, headers=None, json=None, timeout=60):
            key = headers["api-subscription-key"]
            calls.append(key)
            resp = MagicMock()
            if key == "sarvam_1":
                resp.status_code = 402
                resp.text = '{"error":{"message":"No credits available."}}'
            else:
                resp.status_code = 200
                resp.json.return_value = {"audios": [base64.b64encode(b"ID3-sarvam-ok").decode("ascii")]}
            return resp

        with tempfile.TemporaryDirectory() as td:
            out_mp3 = Path(td) / "beat.mp3"
            with patch.dict(
                os.environ,
                {"SARVAM_API_KEY": "sarvam_1", "SARVAM_API_KEY_2": "sarvam_2"},
                clear=False,
            ), patch("requests.post", side_effect=fake_sarvam_post):
                ok = audio_engine._sarvam_beat("नमस्ते", out_mp3, "sarvam_1")
            self.assertTrue(ok)
            self.assertEqual(calls, ["sarvam_1", "sarvam_2"])
            self.assertEqual(out_mp3.read_bytes(), b"ID3-sarvam-ok")

    def test_sarvam_fails_over_to_gemini_tts(self):
        import base64
        from unittest.mock import MagicMock, patch
        from src.yt_studio import audio_engine

        audio_engine._gemini_tts_beat._disabled_keys = set()
        seen_urls = []
        seen_payloads = []

        def fake_gemini_post(url, headers=None, json=None, timeout=60):
            seen_urls.append(url)
            seen_payloads.append(json)
            resp = MagicMock()
            resp.status_code = 200
            resp.json.return_value = {
                "candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(b"RIFF-gemini-wav").decode("ascii")}}]}}]
            }
            return resp

        with tempfile.TemporaryDirectory() as td:
            out_wav = Path(td) / "beat_gemini.wav"
            with patch("requests.post", side_effect=fake_gemini_post):
                ok = audio_engine._gemini_tts_beat("नमस्ते", out_wav, "gem_key_1", voice_name="Orus")
            self.assertTrue(ok)
            self.assertEqual(out_wav.read_bytes(), b"RIFF-gemini-wav")
            self.assertIn("v1beta/models/gemini-3.8-flash-tts:generateContent", seen_urls[0])
            self.assertEqual(
                seen_payloads[0]["contents"][0]["parts"][0]["speechMetadata"]["speaker"],
                "narr",
            )

    def test_remotion_project_builder_and_fallback(self):
        import json
        from unittest.mock import patch
        from src.yt_studio.remotion_renderer import build_remotion_project, render_remotion_horror_video

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = root / "master.wav"
            audio.write_bytes(b"RIFF" + b"\x00" * 40)
            frame = root / "beat_00_ai.png"
            frame.write_bytes(b"\x89PNG\r\n\x1a\n")
            beats = [{"vo": "रात के तीन बजे।", "subtitle": "Raat 3 baje", "camera": "zoom_in", "tone": "dread"}]
            timings = [{"index": 0, "start": 0.0, "end": 2.0, "speech_end": 1.8, "vo": "रात के तीन बजे।"}]
            proj = build_remotion_project(
                project_dir=root / "_remotion",
                beats=beats,
                beat_timings=timings,
                master_audio=audio,
                frame_paths=[frame],
                width=1080,
                height=1920,
                fps=30,
            )
            self.assertTrue((proj / "src" / "HorrorShort.tsx").exists())
            data = json.loads((proj / "src" / "data.json").read_text(encoding="utf-8"))
            self.assertEqual(data["durationInFrames"], 60)
            self.assertEqual(len(data["beats"]), 1)
            self.assertTrue(len(data["words"]) >= 3)
            self.assertTrue(data["includeCaptions"])

            from src.yt_studio.hyperframes_renderer import build_hyperframes_project
            fake_hf = root / "_hyperframes_scenes.mp4"
            fake_hf.write_bytes(b"mp4-bytes")
            hf_proj = build_hyperframes_project(
                project_dir=root / "_hyperframes_scenes",
                beats=beats,
                beat_timings=timings,
                master_audio=audio,
                frame_paths=[frame],
                captions=[],
                include_captions=False,
            )
            self.assertNotIn("cap-page-", hf_proj.read_text(encoding="utf-8"))
            rem_combined = build_remotion_project(
                project_dir=root / "_remotion_combined",
                beats=beats,
                beat_timings=timings,
                master_audio=audio,
                frame_paths=[frame],
                width=1080,
                height=1920,
                fps=30,
                base_video=fake_hf,
            )
            comb_data = json.loads((rem_combined / "src" / "data.json").read_text(encoding="utf-8"))
            self.assertEqual(comb_data["baseVideoSrc"], "video/hyperframes_scenes.mp4")
            self.assertTrue((rem_combined / "public" / "video" / "hyperframes_scenes.mp4").exists())
            # Without remotion CLI installed in test env, returns False cleanly for HyperFrames/FFmpeg fallback
            with patch("src.yt_studio.remotion_renderer._remotion_cli_bin", return_value=None):
                ok = render_remotion_horror_video(
                    beats=beats,
                    beat_timings=timings,
                    master_audio=audio,
                    frame_paths=[frame],
                    work_dir=root,
                    out_mp4=root / "out.mp4",
                    width=1080,
                    height=1920,
                    fps=30,
                )
            self.assertFalse(ok)

    def test_three_d_director_builds_valid_project(self):
        import json
        import wave
        from src.yt_studio.three_d_director import build_3d_project

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = root / "master.wav"
            with wave.open(str(audio), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(16000)
                wf.writeframes(b"\x00\x00" * 16000)
            beats = [
                {"vo": "रात तीन बजे भानगढ़ किले का दरवाज़ा खुला।", "subtitle": "Raat 3 baje Bhangarh gate khula.", "scene": "forest_trail", "tone": "dread"},
                {"vo": "अंदर से कोई आवाज़ आई।", "subtitle": "Andar se aawaz aayi.", "scene": "cliffhanger_end", "tone": "shout", "threat": {"kind": "entity_close"}},
            ]
            timings = [
                {"index": 0, "start": 0.0, "end": 0.5, "vo": beats[0]["vo"]},
                {"index": 1, "start": 0.5, "end": 1.0, "vo": beats[1]["vo"]},
            ]
            proj = build_3d_project(
                beats=beats,
                beat_timings=timings,
                master_audio=audio,
                project_dir=root / "_3d_proj",
                ratio="9:16",
                title="Bhangarh Test",
            )
            self.assertTrue((proj / "story.js").exists())
            self.assertTrue((proj / "script.json").exists())
            tl = json.loads((proj / "work" / "timeline.json").read_text(encoding="utf-8"))
            self.assertEqual(tl["caps"], [])
            self.assertEqual(len(tl["lines"]), 2)


if __name__ == "__main__":
    unittest.main()

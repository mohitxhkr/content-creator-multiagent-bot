"""The style reference must never change who or what is in a narrated moment."""
import base64
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import wave

import cv2

from PIL import Image

from src.yt_studio import shot_direction as shots, video_composer, visual_generator as visuals, weekly_planner


def plan(day):
    story = weekly_planner.scheduled_story(f"2026-12-{day}")
    return shots.prepare_shots(story["beats"], story["cast_bible"], story["setting"], story["id"])


class CartoonShots(unittest.TestCase):
    def test_each_scheduled_line_has_a_distinct_cartoon_brief(self):
        prompts = set()
        for day in range(13, 21):
            for idx, beat in enumerate(plan(day)):
                with self.subTest(day=day, number=idx + 1):
                    prompt = visuals._build_scene_prompt(beat, idx)
                    self.assertIn(beat["prompt"], prompt)
                    self.assertIn("paper-white", prompt)
                    self.assertTrue(beat["shot"])
                    self.assertTrue(beat["camera"])
                    self.assertEqual(set(beat["characters"]), set(beat["visible_cast"]))
                    self.assertTrue(all(beat["visible_cast"].values()))
                    self.assertNotIn(prompt, prompts)
                    prompts.add(prompt)
                    refs, _ = visuals._select_beat_character_refs(beat)
                    identities = {role.lower() for role in beat["visible_cast"]}
                    self.assertTrue(refs)
                    self.assertTrue(all(p.stem in identities | {"hero_ref"} for p in refs))
        self.assertEqual(len(prompts), 108)

    def test_face_reference_cannot_supply_the_standing_pose(self):
        path = visuals.ROOT_DIR / "config" / "hero_ref.png"
        with visuals._reference_rgb(path, 768) as face:
            self.assertEqual(face.size, (272, 291))
            with Image.open(path) as original:
                self.assertEqual(face.tobytes(), original.convert("RGB").crop((352, 380, 624, 671)).tobytes())
        with Image.open(io.BytesIO(visuals._prepare_ref_jpeg(path, 384))) as encoded:
            self.assertEqual(encoded.size, (272, 291))
        with tempfile.TemporaryDirectory() as tmp:
            custom = Path(tmp) / "hero_ref.png"
            Image.new("RGB", (768, 1376)).save(custom)
            with visuals._reference_rgb(custom, 1600) as copied:
                self.assertEqual(copied.size, (768, 1376))

    def test_matching_sibling_portraits_and_distinct_opening_actions(self):
        station = plan(13)
        def portraits(beat):
            return [p.name for p in visuals._select_beat_character_refs(beat)[0]]

        self.assertEqual(portraits(station[0]), ["hero_ref.png", "sister.png"])
        for index in (2, 9, 10, 12):
            self.assertEqual(portraits(station[index]), ["sister.png"])
        self.assertEqual(portraits(station[8]), ["hero_ref.png"])
        self.assertEqual(portraits(dict(station[2], story_id="unrelated")), ["hero_ref.png"])
        self.assertEqual(portraits(dict(station[2], story_id="zombie-platform-part-2")), ["sister.png"])
        self.assertEqual(portraits(dict(station[2], story_id="../zombie-platform")), ["hero_ref.png"])
        self.assertIn("both eyes visible", station[0]["prompt"])
        self.assertIn("cups his free hand", plan(15)[0]["prompt"])
        self.assertIn("tapping the silver watch", plan(19)[0]["prompt"])
        self.assertEqual(len({plan(day)[0]["shot"] for day in (13, 15, 19)}), 3)

    def test_reveal_and_shoe_continuity(self):
        station = plan(13)
        self.assertEqual(visuals._infer_beat_cast_and_shot(station[0])[0], "hero_and_other")
        self.assertEqual(visuals._infer_beat_cast_and_shot(station[12])[0], "other_character")
        self.assertNotIn("Intruder", " ".join(map(shots.illustration_prompt, station[:13])))
        self.assertIn("Intruder", shots.illustration_prompt(station[13]))
        self.assertIn("earlobes", shots.illustration_prompt(station[12]))
        self.assertEqual(station[12]["camera"], "hold")
        fair = plan(15)
        self.assertIn("blank white circle eyes", shots.illustration_prompt(fair[1]))
        self.assertNotIn("zombie", shots.illustration_prompt(fair[3]).lower())
        self.assertNotIn("Chintu", shots.illustration_prompt(fair[10]))
        self.assertIn("white socks only", shots.illustration_prompt(plan(17)[4]))
        self.assertNotIn("blinking green trainers", shots.illustration_prompt(plan(19)[8]))
        self.assertNotIn("beanie", shots.illustration_prompt(plan(16)[1]))

    def test_future_story_shows_only_onscreen_roles(self):
        rows = [
            dict(vo="तभी घंटी बजी।", prompt="A brass bell vibrates", cast="scene_only",
                 characters=[], shot="detail", scene="phone_pov"),
            dict(vo="मेरी माँ दौड़ीं।", prompt="Mother runs to the counter", cast="hero",
                 characters=["Mother"], shot="profile", location="Front desk at dawn"),
        ]
        cast = {"Mother": "blue sari and glasses", "Caller": "red cap"}
        a = shots.prepare_shots(rows, cast, "Jaipur hotel", "desk")
        b = shots.prepare_shots(rows, cast, "Jaipur hotel", "bell")
        self.assertNotEqual(shots.shot_seed(a[0], 0), shots.shot_seed(b[0], 0))
        self.assertEqual(visuals._infer_beat_cast_and_shot(a[0]), ("scene_only", "detail"))
        self.assertFalse(visuals._text_insert(a[0]))
        self.assertTrue(visuals._text_insert(dict(a[0], hud={"phone_msgs": ["Run"]})))
        self.assertEqual(visuals._infer_beat_cast_and_shot(a[1])[0], "other_character")
        prompt = visuals._build_scene_prompt(a[1])
        self.assertIn("blue sari", prompt)
        self.assertIn("Front desk at dawn", prompt)
        for extra in ("red cap", "beanie", "fog", "zombie", "spectral"):
            self.assertNotIn(extra, prompt)

    def test_retry_keeps_reference_action_and_costume(self):
        error = Mock(status_code=400, text="flagged")
        data = io.BytesIO()
        Image.new("RGB", (90, 160), "blue").save(data, format="PNG")
        ok = Mock(status_code=200, text="")
        ok.json.return_value = {"result": {"image": base64.b64encode(data.getvalue()).decode()}}
        beat = plan(13)[12]
        provider = visuals._try_cloudflare_flux_frame
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "CLOUDFLARE_ACCOUNT_ID": "unit", "CLOUDFLARE_API_TOKEN": "test",
            "REQUIRE_AI_VISUALS": "1",
        }, clear=True), patch.object(provider, "_disabled_accts", set(), create=True), patch.object(
            visuals.requests, "post", side_effect=[error, ok]
        ) as post:
            visuals.generate_story_frames([beat], Path(tmp), 90, 160)
            self.assertEqual(post.call_count, 2)
            for call in post.call_args_list:
                prompt = call.kwargs["data"]["prompt"]
                self.assertIn("earlobes", prompt)
                self.assertIn("yellow sweater", prompt)
                self.assertIn("supplied cartoon portrait", prompt)
                self.assertNotIn("orange", prompt)
                sent_image = call.kwargs["files"][0][1][1]
                self.assertEqual(sent_image, visuals._prepare_ref_jpeg(
                    visuals.ROOT_DIR / "config/cast/zombie-platform/sister.png", 384))

    def test_numbered_assets_cannot_jump_to_an_earlier_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "scene_10.png").touch()
            (folder / "beat_03.mp4").touch()
            self.assertIsNone(visuals._resolve_custom_frame(folder, 0))
            self.assertEqual(visuals._resolve_custom_frame(folder, 9).name, "scene_10.png")
            self.assertIsNone(video_composer._resolve_custom_clip(folder, 0))

    def test_encoded_cuts_match_audio_and_reject_stale_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frames = []
            beats = plan(13)[:3]
            timings = []
            start = 0
            for i, (color, end) in enumerate(zip(("red", "lime", "blue"), (0.31, 0.75, 1.25))):
                frame = root / f"beat_{i:02d}_ai.png"
                Image.new("RGB", (180, 320), color).save(frame)
                frames.append([frame])
                timings.append(dict(index=i, start=start, end=end, vo=beats[i]["vo"]))
                start = end
            with wave.open(str(root / "audio.wav"), "wb") as wav:
                wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
                wav.writeframes(bytes(40000))
            audio = {"beat_timings": timings, "master_audio": str(root / "audio.wav")}
            args = (beats, frames, audio, root, root / "test.mp4", 180, 320)
            video = video_composer.compose_video(*args, captions_enabled=False)
            reader = cv2.VideoCapture(str(video))
            colors = []
            try:
                while True:
                    ok, bgr = reader.read()
                    if not ok:
                        break
                    colors.append(int(bgr[160, 90].argmax()))
            finally:
                reader.release()
            # BGR channel switches at ceil(0.31 * 24) and exactly 0.75 * 24.
            self.assertEqual(colors[:30], [2] * 8 + [1] * 10 + [0] * 12)
            timings[1]["vo"] = beats[0]["vo"]
            with self.assertRaisesRegex(ValueError, "visual beat 2"):
                video_composer.compose_video(*args, captions_enabled=False)

    def test_failed_or_identical_fourth_image_cannot_reuse_earlier_art(self):
        for failure in ("duplicate", "quota"):
            def render(prompt, path, width, height, **kwargs):
                idx = int(path.stem.split("_")[1])
                if idx == 3 and failure == "quota":
                    return False
                Image.new("RGB", (width, height), (idx % 3, 25, 20)).save(path)
                return True

            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"REQUIRE_AI_VISUALS": "1"}
            ), patch.object(visuals, "_try_cloud_ai_frame", side_effect=render):
                with self.assertRaisesRegex(RuntimeError, "Beat 4"):
                    visuals.generate_story_frames(plan(15)[:4], Path(tmp), 90, 160)

    def test_failed_optional_portrait_is_skipped_without_blocking_frames(self):
        from src.yt_studio import cartoon_direction

        self.assertEqual(
            cartoon_direction._face_study_design("Ma, 34, low black ponytail, rust kurta and yellow wristband"),
            "Ma, 34, low black ponytail, rust kurta",
        )
        beats = plan(14)[:3]
        beats[0]["visible_cast"] = {"Pihu": "Pihu, 8, braids", "Ma": "Ma, 34, rust kurta and yellow wristband"}
        beats[1]["visible_cast"] = {"Pihu": "Pihu, 8, braids", "Ma": "Ma, 34, rust kurta and yellow wristband"}
        beats[2]["visible_cast"] = {"Pihu": "Pihu, 8, braids"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hero = root / "hero.png"
            Image.new("RGB", (64, 64), "teal").save(hero)
            frames_dir = root / "frames"

            def fake_draw(prompt, path, width, height, shot_type="", **kwargs):
                color = (10 + kwargs.get("retake", 0), 10, 10) if ("Ma" in prompt and shot_type == "portrait") else ((len(prompt) + kwargs.get("retake", 0) * 17) % 240, 90, 120)
                Image.new("RGB", (width, height), color).save(path)
                return True

            def fake_review(targets, refs, previous=None):
                return {
                    idx: ("Redraw hair cleanly." if (beat.get("shot") == "face study" and "Ma" in (beat.get("visible_cast") or {})) else "")
                    for idx, (beat, _path) in targets.items()
                }

            with patch.object(cartoon_direction, "ROOT_DIR", root), patch.dict(
                os.environ, {"GEMINI_API_KEY": "test-key"}
            ), patch.object(visuals, "_try_cloud_ai_frame", side_effect=fake_draw), patch.object(
                cartoon_direction, "review_batch", side_effect=fake_review
            ):
                res = cartoon_direction.direct_frames(beats, frames_dir, 90, 160, hero, "photo-dec26")
                self.assertEqual(sorted(res.keys()), [0, 1, 2])
                self.assertTrue(cartoon_direction.portrait_path("photo-dec26", "pihu").exists())
                self.assertFalse(cartoon_direction.portrait_path("photo-dec26", "ma").exists())

    def test_strict_cloud_ai_fallback_and_review_429_resilience(self):
        import requests
        from src.yt_studio import cartoon_direction, visual_review

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hero = root / "hero.png"
            out = root / "pol.png"
            Image.new("RGB", (64, 64), "teal").save(hero)

            png = io.BytesIO()
            Image.new("RGB", (90, 160), "purple").save(png, format="PNG")
            pol_resp = Mock(status_code=200, headers={"Content-Type": "image/png"}, content=png.getvalue() * 64)

            with patch.dict(
                os.environ,
                {"YT_AUTO_ART_DIRECTION": "1", "REQUIRE_AI_VISUALS": "1", "GEMINI_API_KEY": "", "CLOUDFLARE_ACCOUNT_ID": "", "CLOUDFLARE_API_TOKEN": "", "POLLINATIONS_API_KEY": "pk_live"},
                clear=True,
            ):
                visuals._try_pollinations_frame._disabled = False
                with patch.object(visuals.requests, "get", return_value=pol_resp) as get_mock, patch.object(
                    visuals, "_fit_image_to_canvas", side_effect=lambda raw, p, w, h: Image.new("RGB", (w, h), "purple").save(p)
                ):
                    ok = visuals._try_cloud_ai_frame("Dark hallway", out, 90, 160, ref_images=[hero])
                self.assertTrue(ok)
                self.assertTrue(out.exists())
                self.assertEqual(get_mock.call_count, 1)

            resp_429 = Mock(status_code=429)
            err_429 = requests.HTTPError("429 Too Many Requests", response=resp_429)
            with patch.dict(os.environ, {"GEMINI_API_KEY": "gk_test"}), patch.object(
                visual_review.requests, "post", side_effect=err_429
            ), patch.object(visual_review.time, "sleep"):
                verdicts = visual_review.review_batch({0: (plan(14)[0], out)}, {"hero": hero})
            self.assertEqual(verdicts, {0: ""})

            # Generation failure (not cosmetic review) in frames still raises RuntimeError
            frames_dir = root / "frames"
            beats = plan(14)[:1]
            with patch.object(cartoon_direction, "ROOT_DIR", root), patch.dict(
                os.environ, {"GEMINI_API_KEY": "gk_test"}
            ), patch.object(visuals, "_try_cloud_ai_frame", return_value=False):
                with self.assertRaisesRegex(RuntimeError, "Cartoon review failed for frames 1"):
                    cartoon_direction.direct_frames(beats, frames_dir, 90, 160, hero, "photo-dec26")

            # Anatomy errors (e.g. 3 hands / extra arm) must also fail loudly rather than slipping through
            def draw_unique(prompt, path, width, height, **kwargs):
                Image.new("RGB", (width, height), (20 + kwargs.get("retake", 0) * 15, 40, 60)).save(path)
                return True

            with patch.object(cartoon_direction, "ROOT_DIR", root), patch.dict(
                os.environ, {"GEMINI_API_KEY": "gk_test"}
            ), patch.object(visuals, "_try_cloud_ai_frame", side_effect=draw_unique), patch.object(
                cartoon_direction, "review_batch", return_value={0: "ANATOMY ERROR: lady has three hands; redraw with two arms."}
            ):
                with self.assertRaisesRegex(RuntimeError, "Cartoon review failed for frames 1"):
                    cartoon_direction.direct_frames(beats, frames_dir, 90, 160, hero, "photo-dec26")

            # Overlapping/merged body reports also trigger strict retry blocking and multi-cast prompts include separation
            two_cast_prompt = shots.illustration_prompt(plan(14)[0])
            self.assertIn("zero overlapping or merged bodies", two_cast_prompt)
            with patch.object(cartoon_direction, "ROOT_DIR", root), patch.dict(
                os.environ, {"GEMINI_API_KEY": "gk_test"}
            ), patch.object(visuals, "_try_cloud_ai_frame", side_effect=draw_unique), patch.object(
                cartoon_direction, "review_batch", return_value={0: "Two people overlapping with merged bodies; separate left and right."}
            ):
                with self.assertRaisesRegex(RuntimeError, "Cartoon review failed for frames 1"):
                    cartoon_direction.direct_frames(beats, frames_dir, 90, 160, hero, "photo-dec26")

            self.assertTrue(cartoon_direction._ANATOMY_RE.search("Prop is floating in mid air without grip"))
            self.assertTrue(cartoon_direction._ANATOMY_RE.search("Arm clipping through solid door"))
            self.assertTrue(cartoon_direction._ANATOMY_RE.search("Physically impossible pose with backwards knee"))

            # Hand/finger anatomy errors trigger safe pulled-back framing by attempt >= 2 and recover cleanly
            seen_prompts = []
            def draw_and_record(prompt, path, width, height, **kwargs):
                seen_prompts.append(prompt)
                return draw_unique(prompt, path, width, height, **kwargs)

            call_count = {"n": 0}
            def hand_then_safe(targets, refs, prev=None):
                call_count["n"] += 1
                if call_count["n"] <= 2:
                    return {0: "ANATOMY ERROR: Redraw hand with five fingers instead of six digits."}
                return {}

            with patch.object(cartoon_direction, "ROOT_DIR", root), patch.dict(
                os.environ, {"GEMINI_API_KEY": "gk_test"}
            ), patch.object(visuals, "_try_cloud_ai_frame", side_effect=draw_and_record), patch.object(
                cartoon_direction, "review_batch", side_effect=hand_then_safe
            ):
                out_frames = cartoon_direction.direct_frames(beats, frames_dir, 90, 160, hero, "photo-dec26")
            self.assertIn(0, out_frames)
            self.assertTrue(any("SAFE FRAMING" in p for p in seen_prompts))

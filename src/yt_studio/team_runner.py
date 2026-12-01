"""End-to-end Multi-Agent YouTube 2D Animation Pipeline Runner."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from .audio_engine import synthesize_beats_audio
from .best_time import evaluate_viral_momentum, next_best_publish_at
from .config import ROOT_DIR, ensure_dirs, load_config
from .monetization_guard import audit_monetization_compliance
from .story_engine import generate_story_package
from .thumbnail_gen import generate_thumbnail
from .video_composer import compose_video, extract_short_from_long
from .viral_scout import scan_viral_niches
from .visual_generator import generate_story_frames
from .youtube_api import fetch_recent_channel_videos, has_oauth_credentials, triage_comments, upload_video_package

YT_TOOLS_DIR = ROOT_DIR / "src" / "yt_tools"
if str(YT_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(YT_TOOLS_DIR))

# pyrefly: ignore[missing-import]
from chapters import build_chapters  # noqa: E402
# pyrefly: ignore[missing-import]
from deadair import analyze_cues, load as load_srt  # noqa: E402
# pyrefly: ignore[missing-import]
from hookscore import score_hooks_list  # noqa: E402


def _build_seo_package(pkg: dict[str, Any], chapters_data: dict[str, Any] | None) -> dict[str, Any]:
    title = pkg["winning_package"]["title"]
    genre_key = str(pkg.get("genre", "horror"))
    genre_tag = genre_key.replace("_", " ")
    story_slug = str(pkg.get("id", "")).replace("-", " ")
    fmt = str(pkg.get("format", "short"))
    next_tease = pkg.get("next_part_hook") or f"Aage kya hua Part {int(pkg.get('part', 1)) + 1} mein dekho!"
    first_two = (
        f"{pkg['winning_hook']['hook']} "
        f"{next_tease}"
    )
    chap_lines = ""
    if chapters_data and chapters_data.get("valid"):
        chap_lines = "\n\nChapters:\n" + "\n".join(f"{c['label']} {c['draft_title']}" for c in chapters_data["chapters"])

    part_num = int(pkg.get("part", 1))
    # Focused viral hashtags matching top-performing Hindi animated horror niche without spam stuffing
    fmt_hash = "#shorts " if fmt == "short" else ""
    if "chakwa" in story_slug:
        niche_hashes = "#chakwa #chakwahorror #indianfolklore"
        niche_tags = [
            "chakwa horror story",
            "chakwa story in hindi",
            "indian folklore horror hindi",
            "bypass horror story hindi",
        ]
        niche_query = "chakwa horror story hindi animation"
    elif "lift" in story_slug or "floor" in story_slug:
        niche_hashes = "#liftmystery #urbanlegend #paranormalhindi"
        niche_tags = [
            "haunted lift story hindi",
            "apartment mystery story hindi",
            "urban legend animated hindi",
        ]
        niche_query = "haunted lift hindi animated horror story"
    elif "talkies" in story_slug:
        niche_hashes = "#hauntedcinema #bhootiyakahani #thrillerstory"
        niche_tags = [
            "haunted cinema story hindi",
            "tara talkies horror story",
            "hindi animated horror film",
        ]
        niche_query = "haunted theatre hindi animated horror story"
    else:
        niche_hashes = f"#{genre_key.replace('_', '')} #survivalrules"
        niche_tags = [
            "zombie survival story hindi",
            "survival rules story",
        ]
        niche_query = f"{genre_tag} hindi animated story"

    ch_name = load_config().get("channel", {}).get("name", "LateNight Scares")
    ch_hash = "#" + "".join(c for c in ch_name.lower() if c.isalnum())
    description = (
        f"{first_two}\n\n"
        f"Part {part_num + 1} jald aa raha hai — Subscribe karke bell icon dabao taaki next climax miss na ho!"
        f"{chap_lines}\n\n"
        f"[Original 2D Animated Mystery & Horror Fiction — Made for Entertainment Only]\n"
        f"{fmt_hash}#hindihorrorstory #2danimation #animatedhorror #hindimystery #scarystories {niche_hashes} {ch_hash} #part{part_num}"
    )
    tags = [
        ch_name.lower(),
        "hindi horror story animated",
        "2d horror story hindi",
        "animated horror story",
        "hindi animated horror",
        "scary animated story hindi",
        "2d horror cartoon hindi",
        "hindi mystery short film",
        "horror animation",
        genre_tag,
        story_slug,
        *niche_tags,
    ][:15]
    target_queries = [
        "hindi horror story animated",
        "2d horror story animation hindi",
        niche_query,
    ]
    return {
        "title": title,
        "thumbnail_text": pkg["winning_package"]["thumb"],
        "description": description,
        "tags": tags,
        "target_queries": target_queries,
    }


def run_production_pipeline(
    fmt: str = "short",
    genre: str | None = None,
    topic: str | None = None,
    run_scout: bool = False,
    publish_mode: str = "dry-run",
    extract_shorts_from_long: bool = True,
    use_llm: bool = True,
    series_id: str | None = None,
    part: int = 1,
    custom_frames_dir: Path | None = None,
    custom_clips_dir: Path | None = None,
    override_audio: Path | None = None,
) -> dict[str, Any]:
    """Execute the full multi-agent pipeline from niche research -> 2D animation -> publish manifest."""
    cfg = load_config()
    dirs = ensure_dirs(cfg)
    prod = cfg.get("production", {})

    # 1. Viral Niche Scout
    viral_report = None
    if run_scout:
        viral_report = scan_viral_niches(out_dir=dirs["viral_cache"])
        if not genre:
            genre = viral_report.get("recommended_subgenre")

    # 2. Story & Hook Scoring (/yt-script + /yt-package)
    pkg = generate_story_package(
        fmt=fmt,
        genre=genre,
        topic=topic,
        use_llm=use_llm,
        series_id=series_id,
        part=part,
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_dir = dirs["shorts_dir"] if fmt == "short" else dirs["episodes_dir"]
    work_dir = base_dir / f"{stamp}_{pkg['id']}"
    work_dir.mkdir(parents=True, exist_ok=True)

    # 3. Synthesize TTS + SFX + SRT
    audio_info = synthesize_beats_audio(
        pkg["beats"],
        work_dir=work_dir,
        cfg=cfg,
        tts_backend=prod.get("tts_backend", "hybrid"),
        override_audio=override_audio,
    )

    # 4. Run /yt-edit EDL diagnostic on generated SRT
    cues = load_srt(audio_info["srt_path"])
    edl = analyze_cues(cues, floor=0.45)

    # 5. Generate 2D animated frames (defaulting Part 1 to canonical Twin comic frames)
    if custom_frames_dir is None and pkg.get("id") == "hospital-ward-minus-two":
        default_twin = ROOT_DIR / "output" / "twin_part1_frames"
        if default_twin.exists():
            custom_frames_dir = default_twin
    w, h = prod["short_resolution"] if fmt == "short" else prod["long_resolution"]
    beat_frames = generate_story_frames(
        pkg["beats"],
        frames_dir=work_dir / "frames",
        width=w,
        height=h,
        visual_backend="procedural" if custom_clips_dir else prod.get("visual_backend", "hybrid"),
        frames_per_beat=2,
        custom_frames_dir=custom_frames_dir,
    )

    # 6. Compose final 2D animated MP4
    final_mp4 = work_dir / f"{pkg['id']}_{fmt}.mp4"
    compose_video(
        beats=pkg["beats"],
        beat_frames=beat_frames,
        audio_info=audio_info,
        work_dir=work_dir,
        out_mp4=final_mp4,
        width=w,
        height=h,
        fps=int(prod.get("fps", 30)),
        captions_enabled=bool(prod.get("captions_enabled", True)),
        custom_clips_dir=custom_clips_dir,
    )

    # 7. Generate 1280x720 Pro High-CTR Thumbnail strictly from this video's frames
    thumb_path = work_dir / "thumbnail.png"
    generate_thumbnail(
        thumb_text=pkg["winning_package"]["thumb"] or "MAT KHOLNA",
        scene=pkg["beats"][0].get("scene", "hospital_corridor"),
        out_path=thumb_path,
        use_ai=(prod.get("visual_backend", "twin_only") in ("twin_only", "hybrid", "gemini", "local_sd")),
        episode_badge=pkg.get("episode_badge"),
        thumb_prompt=pkg.get("thumb_prompt"),
        beats=pkg["beats"],
        video_frames=beat_frames,
        video_path=final_mp4,
        topic=pkg.get("topic"),
    )

    # 8. Chapters (/yt-chapters) & SEO (/yt-seo)
    chapters_data = build_chapters(cues, target=5) if (fmt == "long" and len(cues) >= 6) else None
    if chapters_data and pkg.get("chapters_blueprint"):
        # Retitle draft chapters with story blueprint titles where counts align
        for ch_out, ch_bp in zip(chapters_data["chapters"], pkg["chapters_blueprint"]):
            ch_out["draft_title"] = ch_bp["title"]

    seo = _build_seo_package(pkg, chapters_data)

    # 9. Extract vertical Shorts from Long video (/yt-shorts)
    repurposed_shorts: list[dict[str, Any]] = []
    if fmt == "long" and extract_shorts_from_long and len(audio_info["beat_timings"]) >= 8:
        timings = audio_info["beat_timings"]
        # Pick 2 self-contained dramatic spans (~22-35s each)
        spans = [(0, min(4, len(timings) - 1)), (max(5, len(timings) - 5), len(timings) - 1)]
        for s_idx, (b_start, b_end) in enumerate(spans, start=1):
            t0 = timings[b_start]["start"]
            t1 = timings[b_end]["end"]
            if t1 - t0 < 12.0:
                continue
            short_out = work_dir / f"{pkg['id']}_repurposed_short_{s_idx}.mp4"
            extract_short_from_long(final_mp4, t0, t1, short_out)
            repurposed_hook = pkg["beats"][b_start]["vo"]
            repurposed_shorts.append({
                "file": str(short_out),
                "start_sec": t0,
                "end_sec": t1,
                "hook_score": score_hooks_list([repurposed_hook])[0],
                "on_screen_opening": pkg["beats"][b_start].get("subtitle", ""),
            })

    # 10. YPP Monetization & Ad-Suitability Audit + Best-time schedule & YouTube API upload/manifest
    monetization_audit = audit_monetization_compliance(
        pkg=pkg,
        seo=seo,
        beats_timings=audio_info.get("beat_timings"),
        frame_paths=beat_frames,
    )
    slot = next_best_publish_at(fmt=fmt, cfg=cfg)
    manifest = upload_video_package(
        video_path=final_mp4,
        title=seo["title"],
        description=seo["description"],
        tags=seo["tags"],
        thumbnail_path=thumb_path,
        publish_at_utc=slot["publish_at_utc"],
        mode=publish_mode,
        manifest_out=work_dir / "publish_manifest.json",
    )

    summary = {
        "work_dir": str(work_dir),
        "format": fmt,
        "story_id": pkg["id"],
        "series_id": pkg.get("series_id"),
        "part": pkg.get("part", 1),
        "episode_badge": pkg.get("episode_badge"),
        "next_part_hook": pkg.get("next_part_hook", ""),
        "genre": pkg["genre"],
        "video_path": str(final_mp4),
        "thumbnail_path": str(thumb_path),
        "srt_path": audio_info["srt_path"],
        "duration_sec": audio_info["duration"],
        "top_two_hooks": pkg["top_two_hooks"],
        "top_three_titles": pkg["top_three_titles"],
        "edl_summary": {"cuts": len(edl["cuts"]), "removed_sec": edl["removed"]},
        "chapters": chapters_data,
        "seo": seo,
        "monetization_audit": monetization_audit,
        "repurposed_shorts": repurposed_shorts,
        "best_schedule": slot,
        "publish_manifest": manifest,
        "viral_scout_summary": (
            {"recommended_subgenre": viral_report["recommended_subgenre"], "collected": viral_report["collected_count"]}
            if viral_report
            else None
        ),
    }
    (work_dir / "episode_report.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def publish_episode_dir(episode_dir: Path, mode: str = "scheduled") -> dict[str, Any]:
    """Publish an already-rendered episode directory with refreshed viral SEO, YPP check, and High-CTR thumbnail."""
    episode_dir = Path(episode_dir)
    report_path = episode_dir / "episode_report.json"
    if not report_path.exists():
        raise FileNotFoundError(f"episode_report.json not found in {episode_dir}")
    report = json.loads(report_path.read_text(encoding="utf-8"))

    cfg = load_config()
    fmt = str(report.get("format", "short"))
    story_id = str(report.get("story_id", ""))
    part = int(report.get("part", 1))
    pkg = generate_story_package(fmt=fmt, series_id=story_id, part=part, use_llm=False)

    seo = _build_seo_package(pkg, report.get("chapters"))
    timings_path = episode_dir / "beat_timings.json"
    beats_timings = json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.exists() else None
    frames_dir = episode_dir / "frames"
    frame_groups = (
        [[p] for p in sorted(frames_dir.iterdir()) if p.suffix.lower() in (".png", ".jpg", ".jpeg")]
        if frames_dir.exists()
        else None
    )
    monetization_audit = audit_monetization_compliance(
        pkg=pkg,
        seo=seo,
        beats_timings=beats_timings,
        frame_paths=frame_groups,
    )
    if mode != "dry-run" and monetization_audit.get("ad_suitability") == "YELLOW_RISK":
        raise ValueError(
            f"Blocked YouTube publish: episode {episode_dir.name} has YELLOW_RISK ad suitability flags "
            f"{monetization_audit.get('early_30s_ad_flags')}."
        )

    video_path = Path(report["video_path"])
    thumb_path = Path(report["thumbnail_path"])
    slot = next_best_publish_at(fmt=fmt, cfg=cfg)
    manifest = upload_video_package(
        video_path=video_path,
        title=seo["title"],
        description=seo["description"],
        tags=seo["tags"],
        thumbnail_path=thumb_path,
        publish_at_utc=slot["publish_at_utc"],
        mode=mode,
        manifest_out=episode_dir / "publish_manifest.json",
    )

    report["seo"] = seo
    report["monetization_audit"] = monetization_audit
    report["best_schedule"] = slot
    report["publish_manifest"] = manifest
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "episode_dir": str(episode_dir),
        "title": seo["title"],
        "seo": seo,
        "monetization_audit": monetization_audit,
        "best_schedule": slot,
        "publish_manifest": manifest,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Agent YouTube 2D Animation Studio Runner")
    parser.add_argument("--format", choices=["short", "long", "both"], default="short")
    parser.add_argument("--genre", default=None)
    parser.add_argument("--topic", default=None)
    parser.add_argument("--series", default=None, help="Series slug for multi-part serialized continuity")
    parser.add_argument("--part", type=int, default=1, help="Episode/Part number (1, 2, 3...)")
    parser.add_argument("--frames-dir", default=None, help="Optional folder of custom 2D images (beat_00.png...)")
    parser.add_argument("--clips-dir", default=None, help="Optional folder of 8-10s MP4 clips (e.g. Google Flow) to stitch")
    parser.add_argument("--audio-file", default=None, help="Optional pre-recorded MP3/WAV narration (or folder of beat_XX.mp3) e.g. exported Bunty audio")
    parser.add_argument("--scout", action="store_true", help="Run live yt-dlp viral niche scout first")
    parser.add_argument("--publish", choices=["dry-run", "scheduled", "public"], default="dry-run")
    parser.add_argument("--publish-dir", default=None, help="Publish an already-rendered episode folder directly with updated SEO & thumbnail")
    parser.add_argument("--no-llm", action="store_true", help="Use offline original story templates")
    parser.add_argument("--check-momentum", action="store_true", help="Check channel viral momentum via YouTube API")
    args = parser.parse_args()

    if args.publish_dir:
        mode = "scheduled" if args.publish == "dry-run" else args.publish
        res = publish_episode_dir(Path(args.publish_dir), mode=mode)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if args.check_momentum:
        ok, sec, _ = has_oauth_credentials()
        if not ok:
            print(json.dumps({"status": "no_oauth", "expected_secret": str(sec)}, indent=2))
            return
        vids = fetch_recent_channel_videos()
        print(json.dumps(evaluate_viral_momentum(vids), indent=2, ensure_ascii=False))
        return

    formats = ["long", "short"] if args.format == "both" else [args.format]
    results = []
    for f in formats:
        res = run_production_pipeline(
            fmt=f,
            genre=args.genre,
            topic=args.topic,
            run_scout=args.scout,
            publish_mode=args.publish,
            use_llm=not args.no_llm,
            series_id=args.series,
            part=args.part,
            custom_frames_dir=Path(args.frames_dir) if args.frames_dir else None,
            custom_clips_dir=Path(args.clips_dir) if args.clips_dir else None,
            override_audio=Path(args.audio_file) if args.audio_file else None,
        )
        results.append(res)
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

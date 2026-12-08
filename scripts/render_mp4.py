#!/usr/bin/env python3
"""Render the same integer-frame edit list consumed by the project exporters."""

import argparse
import json
from pathlib import Path, PurePosixPath
import subprocess
import tempfile

from video_spec import read_video_spec


def integer(value, field, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return value


def samples(frame, fps):
    # Round absolute boundaries so adjacent clips remain sample-aligned.
    return (frame * 48_000 * fps.denominator + fps.numerator // 2) // fps.numerator


def build_command(manifest, output):
    data = json.loads(manifest.read_text(encoding="utf-8"))
    width, height, fps = read_video_spec(data)
    length = integer(data["duration_frames"], "duration_frames", 1)
    time_base = f"{fps.denominator}/{fps.numerator}"

    args = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-f", "lavfi", "-i", f"color=c=black:s={width}x{height}:r={fps}",
    ]
    filters = [f"[0:v]trim=end_frame={length},setpts=PTS-STARTPTS[v0]"]
    canvas = "v0"
    audio = []
    next_input = 1
    package = manifest.parent.resolve()

    for track in data["tracks"]:
        kind = track["kind"]
        if kind not in {"video", "audio"}:
            raise ValueError(f"Unknown track kind: {kind!r}")
        previous_end = 0

        for clip in sorted(track["clips"], key=lambda clip: clip["start_frame"]):
            start = integer(clip["start_frame"], "start_frame")
            count = integer(clip["duration_frames"], "clip duration_frames", 1)
            trim = integer(clip.get("source_in_frame", 0), "source_in_frame")
            end = start + count
            if start < previous_end or end > length:
                raise ValueError(f"Overlapping or out-of-range clip in {track['name']!r}")
            previous_end = end
            relative = PurePosixPath(clip["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Clip paths must be relative to the timeline folder")
            source = package.joinpath(*relative.parts).resolve()
            if package not in source.parents or not source.is_file():
                raise ValueError(f"Missing or out-of-package media: {relative}")

            index = next_input
            next_input += 1
            args.extend(["-i", str(source)])
            if kind == "video":
                filters.append(
                    f"[{index}:v:0]fps={fps},trim=start_frame={trim}:end_frame={trim + count},"
                    f"settb={time_base},setpts=PTS-STARTPTS+{start},format=rgba,"
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease:"
                    "force_divisible_by=2,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black@0,"
                    f"setsar=1[layer{index}]"
                )
                # Video tracks appear from bottom to top in the input manifest.
                filters.append(
                    f"[{canvas}][layer{index}]overlay=eof_action=pass:repeatlast=0:"
                    f"enable='between(n,{start},{end - 1})'"
                    f"[v{index}]"
                )
                canvas = f"v{index}"
            else:
                start_sample = samples(start, fps)
                end_sample = samples(end, fps)
                trim_sample = samples(trim, fps)
                trim_end = trim_sample + end_sample - start_sample
                filters.append(
                    f"[{index}:a:0]aresample=48000,aformat=channel_layouts=stereo,"
                    f"atrim=start_sample={trim_sample}:end_sample={trim_end},"
                    f"asetpts=PTS-STARTPTS,adelay={start_sample}S:all=1[a{index}]"
                )
                audio.append(f"[a{index}]")

    args.extend(["-filter_complex_threads", "1"])
    if audio:
        total = samples(length, fps)
        filters.append(
            f"{''.join(audio)}amix=inputs={len(audio)}:normalize=0,"
            f"alimiter=limit=0.95:level=false:latency=true,apad=whole_len={total},"
            f"atrim=end_sample={total}[mix]"
        )
    args.extend(["-filter_complex", ";".join(filters), "-map", f"[{canvas}]"])
    if audio:
        args.extend(["-map", "[mix]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
    # Both filter outputs are already trimmed. A video packet limit can stop
    # the mux before the AAC encoder drains its final samples.
    return args + [
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movie_timescale", "48000", "-movflags", "+faststart", str(output),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    output = options.output.resolve()
    if output.suffix.lower() != ".mp4":
        parser.error("output must have the .mp4 extension")
    if output.exists():
        parser.error("output already exists; select a new path")
    output.parent.mkdir(parents=True, exist_ok=True)

    try:
        with tempfile.TemporaryDirectory(prefix="mg-render-", dir=output.parent) as directory:
            temporary = Path(directory) / "master.mp4"
            command = build_command(options.timeline.resolve(), temporary)
            subprocess.run(command, check=True)
            temporary.replace(output)
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"render failed: {error}\n")
    print(output)


if __name__ == "__main__":
    main()

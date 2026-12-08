#!/usr/bin/env python3
"""Write a Final Cut Pro FCPXML 1.10 project from an integer-frame timeline."""

import argparse
from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from video_spec import read_video_spec


@dataclass(frozen=True)
class Clip:
    path: Path
    timeline_in: int
    length: int
    source_in: int


@dataclass(frozen=True)
class Track:
    name: str
    kind: str
    clips: list


def read_int(data, key, minimum, default=None):
    value = data.get(key, default)
    if type(value) is not int or value < minimum:
        raise ValueError(f"{key} must be an integer of at least {minimum}")
    return value


def read_tracks(data, media_root, timeline_length):
    tracks = []
    for track in data["tracks"]:
        kind = track["kind"]
        if kind not in ("video", "audio"):
            raise ValueError(f"Unsupported track kind: {kind}")
        name = track["name"]
        clips = []
        for item in track["clips"]:
            path = (media_root / item["path"]).resolve()
            if Path(item["path"]).is_absolute() or not path.is_relative_to(media_root):
                raise ValueError(f"Media must be inside the timeline folder: {item['path']}")
            if not path.is_file():
                raise ValueError(f"Media file not found: {path}")
            clips.append(Clip(
                path,
                read_int(item, "start_frame", 0),
                read_int(item, "duration_frames", 1),
                read_int(item, "source_in_frame", 0, default=0),
            ))
        clips.sort(key=lambda clip: clip.timeline_in)
        previous_end = 0
        for clip in clips:
            if clip.timeline_in < previous_end:
                raise ValueError(f"Clips overlap on track {name!r}: {clip.path.name}")
            previous_end = clip.timeline_in + clip.length
            if previous_end > timeline_length:
                raise ValueError(f"Clip extends beyond the timeline: {clip.path.name}")
        tracks.append(Track(name, kind, clips))
    if not any(track.clips for track in tracks):
        raise ValueError("The timeline has no media clips")
    return tracks


def seconds(value):
    return f"{value}s"


def ratio(value):
    try:
        return Fraction(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return Fraction(0)


def media_duration(stream, fallback):
    ticks = ratio(stream.get("duration_ts"))
    time_base = ratio(stream.get("time_base"))
    return ticks * time_base or ratio(stream.get("duration")) or fallback


def probe(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(result.stdout)
    video = [
        stream for stream in data["streams"]
        if stream["codec_type"] == "video" and not stream.get("disposition", {}).get("attached_pic")
    ]
    audio = [stream for stream in data["streams"] if stream["codec_type"] == "audio"]
    fallback_duration = ratio(data.get("format", {}).get("duration"))
    return video[:1], audio, fallback_duration


def sound_role(name):
    name = name.strip().casefold()
    if any(word in name for word in ("配乐", "音乐", "music", "bgm")):
        return "music"
    if name in ("fx", "sfx") or any(word in name for word in ("音效", "effect")):
        return "effects"
    return "dialogue"


class Project:
    def __init__(self, name, width, height, fps, length):
        self.fps = Fraction(fps)
        self.length = length
        self.xml = ET.Element("fcpxml", {"version": "1.10"})
        self.resources = ET.SubElement(self.xml, "resources")
        self.formats = {}
        self.assets = {}
        sequence_format = self.add_format(width, height, self.fps)
        library = ET.SubElement(self.xml, "library")
        event = ET.SubElement(library, "event", name=name)
        project = ET.SubElement(event, "project", name=name)
        sequence = ET.SubElement(
            project,
            "sequence",
            format=sequence_format,
            duration=self.at_frame(length),
            tcStart="0s",
            tcFormat="NDF",
            audioLayout="stereo",
            audioRate="48k",
        )
        self.spine = ET.SubElement(sequence, "spine")

    def at_frame(self, frame):
        return seconds(Fraction(frame, self.fps))

    def add_format(self, width, height, frame_rate):
        key = (width, height, frame_rate)
        if key not in self.formats:
            resource_id = f"r{len(self.resources) + 1}"
            attrs = {"id": resource_id, "width": str(width), "height": str(height)}
            if frame_rate:
                attrs["frameDuration"] = seconds(1 / frame_rate)
            else:
                attrs["name"] = "FFVideoFormatRateUndefined"
            ET.SubElement(self.resources, "format", attrs)
            self.formats[key] = resource_id
        return self.formats[key]

    def asset(self, clip, kind):
        if clip.path not in self.assets:
            video, audio, fallback = probe(clip.path)
            lengths = {}
            if video:
                lengths["video"] = media_duration(video[0], fallback)
            if audio:
                lengths["audio"] = media_duration(audio[0], fallback)
            if not lengths:
                raise ValueError(f"No supported media streams: {clip.path.name}")

            # A still image is represented as a zero-duration video resource.
            still = (
                video and not audio and not lengths["video"]
                and clip.path.suffix.lower() in {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}
            )
            attrs = {"name": clip.path.stem, "start": "0s", "duration": seconds(max(lengths.values()))}
            if video:
                stream = video[0]
                frame_rate = ratio(stream.get("r_frame_rate")) or self.fps
                attrs.update(
                    hasVideo="1",
                    videoSources="1",
                    format=self.add_format(
                        stream["width"], stream["height"], Fraction(0) if still else frame_rate
                    ),
                )
            if audio:
                attrs.update(
                    hasAudio="1",
                    audioSources=str(len(audio)),
                    audioChannels=str(audio[0].get("channels", 2)),
                    audioRate=str(audio[0].get("sample_rate", "48000")),
                )
            attrs["id"] = f"r{len(self.resources) + 1}"
            asset = ET.SubElement(self.resources, "asset", attrs)
            ET.SubElement(asset, "media-rep", kind="original-media", src=clip.path.as_uri())
            self.assets[clip.path] = (attrs["id"], lengths, bool(still))

        asset_id, lengths, still = self.assets[clip.path]
        if kind not in lengths:
            raise ValueError(f"No {kind} stream in {clip.path.name}")
        if still:
            if clip.source_in:
                raise ValueError(f"A still image cannot have a source trim: {clip.path.name}")
        elif Fraction(clip.source_in + clip.length, self.fps) > lengths[kind] + Fraction(1, 1000):
            raise ValueError(f"Source trim exceeds the {kind} duration: {clip.path.name}")
        return asset_id

    def add_clip(self, parent, clip, track, offset, lane):
        attrs = {
            "ref": self.asset(clip, track.kind),
            "name": clip.path.stem,
            "offset": self.at_frame(offset),
            "start": self.at_frame(clip.source_in),
            "duration": self.at_frame(clip.length),
            "srcEnable": track.kind,
        }
        if lane:
            attrs["lane"] = str(lane)
        if track.kind == "audio":
            attrs["audioRole"] = sound_role(track.name)
        node = ET.SubElement(parent, "asset-clip", attrs)
        ET.SubElement(node, "note").text = track.name
        return node

    def add_gap(self, start, length):
        return ET.SubElement(
            self.spine,
            "gap",
            name="Gap",
            offset=self.at_frame(start),
            start="0s",
            duration=self.at_frame(length),
        )

    def add_tracks(self, tracks):
        video_tracks = [track for track in tracks if track.kind == "video" and track.clips]
        audio_tracks = [track for track in tracks if track.kind == "audio" and track.clips]

        # The bottom video track is FCP's magnetic primary storyline. Connected clips
        # are attached to the primary clip or gap under their start frame.
        anchors = []
        current = 0
        if video_tracks:
            primary = video_tracks[0]
            for clip in primary.clips:
                if clip.timeline_in > current:
                    anchors.append((current, 0, self.add_gap(current, clip.timeline_in - current)))
                node = self.add_clip(self.spine, clip, primary, clip.timeline_in, lane=0)
                anchors.append((clip.timeline_in, clip.source_in, node))
                current = clip.timeline_in + clip.length
        if current < self.length:
            anchors.append((current, 0, self.add_gap(current, self.length - current)))

        anchor_starts = [start for start, _, _ in anchors]
        for group, direction in ((video_tracks[1:], 1), (audio_tracks, -1)):
            for lane, track in enumerate(group, 1):
                for clip in track.clips:
                    index = bisect_right(anchor_starts, clip.timeline_in) - 1
                    anchor_start, anchor_source_in, parent = anchors[index]
                    offset = clip.timeline_in - anchor_start + anchor_source_in
                    self.add_clip(parent, clip, track, offset, lane * direction)

    def write(self, output):
        ET.indent(self.xml)
        body = ET.tostring(self.xml, encoding="utf-8")
        header = b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n'
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="mg-fcpxml-", dir=output.parent) as directory:
            pending = Path(directory) / output.name
            pending.write_bytes(header + body + b"\n")
            pending.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".fcpxml":
        parser.error("output must end in .fcpxml")
    try:
        path = args.timeline.resolve()
        data = json.loads(path.read_text(encoding="utf-8"))
        width, height, fps = read_video_spec(data)
        length = read_int(data, "duration_frames", 1)
        project = Project(data["name"], width, height, fps, length)
        project.add_tracks(read_tracks(data, path.parent, length))
        project.write(args.output)
    except subprocess.CalledProcessError as error:
        parser.exit(2, f"FCPXML export failed (ffprobe): {error.stderr.strip()}\n")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"FCPXML export failed: {error}\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Write a native Shotcut multitrack project from a frame-based media timeline."""

import argparse
import json
import math
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

from video_spec import read_video_spec


def add_property(element, name, value):
    ET.SubElement(element, "property", name=name).text = str(value)


def integer(data, key, minimum):
    value = data.get(key)
    if type(value) is not int or value < minimum:
        raise ValueError(f"{key} must be an integer >= {minimum}")
    return value


def media_path(timeline_path, clip):
    resource = clip.get("path")
    if not isinstance(resource, str) or not resource or Path(resource).is_absolute():
        raise ValueError("Clip path must be relative to timeline.json")
    path = (timeline_path.parent / resource).resolve()
    if not path.is_file():
        raise ValueError(f"Missing media file: {path}")
    return path


def add_transition(tractor, service, a_track, b_track, **properties):
    transition = ET.SubElement(tractor, "transition")
    add_property(transition, "a_track", a_track)
    add_property(transition, "b_track", b_track)
    add_property(transition, "mlt_service", service)
    for name, value in properties.items():
        add_property(transition, name, value)


def export_shotcut(timeline_path, output):
    timeline = json.loads(timeline_path.read_text(encoding="utf-8-sig"))
    name = timeline["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Timeline name must be a non-empty string")
    width, height, fps = read_video_spec(timeline)
    duration = integer(timeline, "duration_frames", 1)
    tracks = timeline["tracks"]
    if not isinstance(tracks, list) or not tracks:
        raise ValueError("Timeline needs at least one track")
    if output.suffix.lower() != ".mlt":
        raise ValueError("Shotcut project output must have the .mlt extension")

    aspect_divisor = math.gcd(width, height)
    mlt = ET.Element("mlt", {"LC_NUMERIC": "C", "title": name})
    ET.SubElement(mlt, "profile", {
        "description": name,
        "width": str(width), "height": str(height),
        "frame_rate_num": str(fps.numerator), "frame_rate_den": str(fps.denominator),
        "progressive": "1", "sample_aspect_num": "1", "sample_aspect_den": "1",
        "display_aspect_num": str(width // aspect_divisor),
        "display_aspect_den": str(height // aspect_divisor), "colorspace": "709",
    })

    black = ET.SubElement(mlt, "producer", {"id": "black", "in": "0", "out": str(duration - 1)})
    add_property(black, "mlt_service", "color")
    add_property(black, "resource", "0")
    add_property(black, "mlt_image_format", "rgba")
    add_property(black, "length", duration)
    add_property(black, "eof", "pause")
    add_property(black, "set.test_audio", 0)

    # Define media producers ahead of the playlists that reference them.
    chains = {}
    track_playlists = []
    for index, track in enumerate(tracks, 1):
        kind = track["kind"]
        if kind not in {"video", "audio"}:
            raise ValueError(f"Unsupported track kind: {kind}")
        track_name = track["name"]
        if not isinstance(track_name, str) or not track_name.strip():
            raise ValueError("Track name must be a non-empty string")
        playlist = ET.Element("playlist", id=f"track{index}")
        add_property(playlist, "shotcut:name", track_name)
        add_property(playlist, f"shotcut:{kind}", 1)
        clips = sorted(track["clips"], key=lambda clip: integer(clip, "start_frame", 0))
        cursor = 0
        for clip in clips:
            start = integer(clip, "start_frame", 0)
            length = integer(clip, "duration_frames", 1)
            source_in = integer({"source_in_frame": clip.get("source_in_frame", 0)}, "source_in_frame", 0)
            if start < cursor:
                raise ValueError(f"Overlapping clips on track {track_name}")
            if start + length > duration:
                raise ValueError(f"Clip extends beyond the timeline on track {track_name}")
            path = media_path(timeline_path, clip)
            key = (path, kind)
            if key not in chains:
                chain_id = f"source{len(chains)}"
                chain = ET.SubElement(mlt, "chain", id=chain_id)
                # MLT's XML reader resolves resources from the .mlt's directory.
                resource = Path(os.path.relpath(path, output.parent)).as_posix()
                add_property(chain, "resource", resource)
                add_property(chain, "mlt_service", "avformat")
                add_property(chain, "eof", "pause")
                add_property(chain, "shotcut:caption", path.name)
                add_property(chain, "audio_index" if kind == "video" else "video_index", -1)
                chains[key] = chain_id
            if start > cursor:
                ET.SubElement(playlist, "blank", length=str(start - cursor))
            ET.SubElement(playlist, "entry", {
                "producer": chains[key], "in": str(source_in), "out": str(source_in + length - 1),
            })
            cursor = start + length
        if not clips:
            ET.SubElement(playlist, "blank", length="1")
        track_playlists.append((playlist, kind))

    background = ET.SubElement(mlt, "playlist", id="background")
    ET.SubElement(background, "entry", {"producer": "black", "in": "0", "out": str(duration - 1)})
    bin_playlist = ET.SubElement(mlt, "playlist", id="main_bin")
    add_property(bin_playlist, "xml_retain", 1)
    add_property(bin_playlist, "shotcut:playlist", 1)
    for chain_id in chains.values():
        ET.SubElement(bin_playlist, "entry", producer=chain_id)
    for playlist, _ in track_playlists:
        mlt.append(playlist)

    tractor = ET.SubElement(mlt, "tractor", {"id": "tractor", "in": "0", "out": str(duration - 1)})
    add_property(tractor, "shotcut", 1)
    ET.SubElement(tractor, "track", producer="background")
    for playlist, kind in track_playlists:
        attributes = {"producer": playlist.attrib["id"]}
        if kind == "audio":
            attributes["hide"] = "video"
        ET.SubElement(tractor, "track", attributes)

    # Shotcut composites all upper tracks into the lowest video track.
    bottom_video = 0
    for index, (_, kind) in enumerate(track_playlists, 1):
        add_transition(tractor, "mix", 0, index, always_active=1, sum=1)
        if kind == "video":
            add_transition(tractor, "qtblend", bottom_video, index, disable=int(bottom_video == 0), threads=0)
            if bottom_video == 0:
                bottom_video = index

    output.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(mlt, space="  ")
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        pending = Path(directory) / output.name
        ET.ElementTree(mlt).write(pending, encoding="utf-8", xml_declaration=True)
        pending.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path, help="Frame-based timeline.json")
    parser.add_argument("output", type=Path, help="Output Shotcut project (.mlt)")
    args = parser.parse_args()
    try:
        export_shotcut(args.timeline.resolve(), args.output.resolve())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Shotcut export failed: {exc}\n")


if __name__ == "__main__":
    main()

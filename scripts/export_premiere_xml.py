#!/usr/bin/env python3
"""Export an integer-frame timeline as legacy XML for Adobe Premiere import."""

import argparse
from fractions import Fraction
from functools import lru_cache
from itertools import count
import json
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
from xml.etree import ElementTree as ET

from video_spec import read_video_spec


def node(parent, tag, value=None, **attributes):
    child = ET.SubElement(parent, tag, attributes)
    if value is not None:
        child.text = str(value)
    return child


def fields(parent, **values):
    for name, value in values.items():
        node(parent, name, value)


def rate(parent, fps):
    ntsc = fps.denominator != 1
    timebase = fps * Fraction(1001, 1000) if ntsc else fps
    if timebase.denominator != 1:
        raise ValueError(
            f"XMEML cannot express {fps} fps exactly. Use an integer frame rate "
            "or an integer multiplied by 1000/1001, such as 30000/1001."
        )
    fields(node(parent, "rate"), timebase=timebase.numerator, ntsc="TRUE" if ntsc else "FALSE")


def timecode(parent, fps):
    code = node(parent, "timecode")
    rate(code, fps)
    fields(code, string="00:00:00:00", frame=0, displayformat="NDF")


def video_format(parent, fps, width, height):
    sample = node(parent, "samplecharacteristics")
    rate(sample, fps)
    fields(sample, width=width, height=height, anamorphic="FALSE",
           pixelaspectratio="square", fielddominance="none")


def audio_format(parent, sample_rate, depth=16, channels=None):
    sample = node(parent, "samplecharacteristics")
    fields(sample, depth=depth, samplerate=sample_rate)
    if channels is not None:
        node(sample, "channelcount", channels)


@lru_cache(maxsize=None)
def probe(path, kind, fps):
    output = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", kind[0] + ":0",
        "-show_streams", "-show_format", "-of", "json", str(path),
    ], text=True)
    data = json.loads(output)
    if not data.get("streams"):
        raise ValueError(f"{path.name} has no {kind} stream")
    stream = data["streams"][0]
    if kind == "video":
        actual_rate = stream.get("avg_frame_rate")
        if actual_rate in (None, "0/0") or Fraction(actual_rate) != fps:
            raise ValueError(f"Normalize {path.name} to {fps} fps before XML export")
    count = stream.get("nb_frames") if kind == "video" else None
    if count in (None, "N/A"):
        ticks = stream.get("duration_ts")
        if ticks not in (None, "N/A") and stream.get("time_base"):
            seconds = int(ticks) * Fraction(stream["time_base"])
        else:
            seconds = stream.get("duration") or data.get("format", {}).get("duration")
        count = round(Fraction(seconds) * fps) if seconds not in (None, "N/A") else 0
    return stream, int(count)


def integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def media_path(package, value):
    relative = PurePosixPath(value)
    if relative.is_absolute() or ".." in relative.parts or "\\" in value:
        raise ValueError("media path must be relative to the timeline folder")
    path = package.joinpath(*relative.parts).resolve()
    if package not in path.parents or not path.is_file():
        raise ValueError(f"Missing or out-of-package media: {value}")
    return path


def tracks_from_manifest(data, package, fps, length):
    for track in data["tracks"]:
        kind = track["kind"]
        if kind not in {"video", "audio"}:
            raise ValueError(f"Unknown track kind: {kind!r}")
        clips = []
        previous_end = 0
        for clip in sorted(track["clips"], key=lambda item: item["start_frame"]):
            start = integer(clip["start_frame"], "start_frame")
            duration = integer(clip["duration_frames"], "clip duration_frames", 1)
            trim = integer(clip.get("source_in_frame", 0), "source_in_frame")
            end = start + duration
            if start < previous_end or end > length:
                raise ValueError(f"Overlapping or out-of-range clip in {track['name']!r}")
            previous_end = end
            path = media_path(package, clip["path"])
            stream, available = probe(path, kind, fps)
            if trim + duration > available:
                raise ValueError(f"{path.name} has only {available} source frames")
            clips.append((path, stream, available, start, end, trim, trim + duration))
        yield track["name"], kind, clips


def add_file(item, clip, kind, fps, files):
    path, stream, available, *_ = clip
    key = (path, kind)
    new = key not in files
    file_id = files.setdefault(key, f"file-{len(files) + 1}")
    file = node(item, "file", id=file_id)
    if not new:
        return
    uri = path.as_uri().replace("file:///", "file://localhost/", 1)
    fields(file, name=path.name, pathurl=uri)
    rate(file, fps)
    node(file, "duration", available)
    timecode(file, fps)
    # Only the selected stream is put on the timeline. Video items have no
    # linked source-audio items unless an explicit audio track references it.
    stream_format = node(node(file, "media"), kind)
    if kind == "video":
        video_format(stream_format, fps, stream["width"], stream["height"])
    else:
        depth = stream.get("bits_per_sample") or stream.get("bits_per_raw_sample") or 16
        audio_format(stream_format, stream["sample_rate"], depth, stream["channels"])


def add_clip(track, clip, kind, fps, file_ids, clip_id, channel=1, channels=1):
    path, stream, available, start, end, trim, source_out = clip
    item = node(track, "clipitem", id=clip_id, frameBlend="FALSE")
    fields(item, name=path.name, enabled="TRUE", duration=available)
    rate(item, fps)
    fields(item, start=start, end=end, **{"in": trim, "out": source_out})
    if kind == "video":
        pixel_format = stream.get("pix_fmt", "")
        alpha_formats = ("rgba", "bgra", "argb", "abgr", "yuva", "gbrap", "ya")
        fields(item, alphatype="straight" if pixel_format.startswith(alpha_formats) else "none",
               pixelaspectratio="square", anamorphic="FALSE")
    else:
        item.set("premiereChannelType", "stereo" if channels == 2 else "mono")
    add_file(item, clip, kind, fps, file_ids)
    fields(node(item, "sourcetrack"), mediatype=kind, trackindex=channel)
    return item


def add_audio_tracks(audio, clips, name, fps, file_ids, next_id, track_index):
    source_channels = {clip[1]["channels"] for clip in clips}
    if source_channels not in (set(), {1}, {2}):
        raise ValueError(f"Audio track {name!r} must use consistently mono or stereo media")
    channels = next(iter(source_channels), 1)
    groups = []
    for channel in range(1, channels + 1):
        track = node(audio, "track", **{
            "MZ.TrackName": name,
            "currentExplodedTrackIndex": str(channel - 1),
            "totalExplodedTrackCount": str(channels),
            "premiereTrackType": "Stereo" if channels == 2 else "Mono",
        })
        items = [
            add_clip(track, clip, "audio", fps, file_ids, f"clipitem-{next(next_id)}",
                     channel, channels)
            for clip in clips
        ]
        fields(track, enabled="TRUE", locked="FALSE")
        if channels == 2:
            node(track, "outputchannelindex", channel)
        groups.append(items)
    if channels == 2:
        for clip_index, family in enumerate(zip(*groups), 1):
            for item in family:
                for group_index, linked in enumerate(family):
                    fields(node(item, "link"), linkclipref=linked.get("id"), mediatype="audio",
                           trackindex=track_index + group_index, clipindex=clip_index, groupindex=1)
    return track_index + channels


def build_tree(manifest):
    data = json.loads(manifest.read_text(encoding="utf-8"))
    width, height, fps = read_video_spec(data)
    length = integer(data["duration_frames"], "duration_frames", 1)
    root = ET.Element("xmeml", version="4")
    sequence = node(root, "sequence", id="sequence-1", explodedTracks="true")
    fields(sequence, name=data["name"], duration=length)
    rate(sequence, fps)
    timecode(sequence, fps)
    media = node(sequence, "media")
    video = node(media, "video")
    video_format(node(video, "format"), fps, width, height)
    audio = node(media, "audio")
    node(audio, "numOutputChannels", 2)
    audio_format(node(audio, "format"), 48_000)
    outputs = node(audio, "outputs")
    for channel in (1, 2):
        group = node(outputs, "group")
        fields(group, index=channel, numchannels=1, downmix=0)
        node(node(group, "channel"), "index", channel)

    next_id = count(1)
    file_ids = {}
    audio_index = 1
    for name, kind, clips in tracks_from_manifest(data, manifest.parent, fps, length):
        if kind == "video":
            track = node(video, "track", **{"MZ.TrackName": name})
            for clip in clips:
                add_clip(track, clip, kind, fps, file_ids, f"clipitem-{next(next_id)}")
            fields(track, enabled="TRUE", locked="FALSE")
        else:
            audio_index = add_audio_tracks(audio, clips, name, fps, file_ids, next_id, audio_index)
    ET.indent(root, space="  ")
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    output = options.output.resolve()
    if output.suffix.lower() != ".xml":
        parser.error("output must have the .xml extension")
    if output.exists():
        parser.error("output already exists; select a new path")
    try:
        root = build_tree(options.timeline.resolve())
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="mg-premiere-", dir=output.parent) as directory:
            temporary = Path(directory) / output.name
            temporary.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'
                                  + ET.tostring(root, encoding="utf-8") + b"\n")
            temporary.replace(output)
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"XML export failed: {error}\n")
    print(output)


if __name__ == "__main__":
    main()

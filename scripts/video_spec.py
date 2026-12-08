"""Read the same canvas size and exact frame rate for every output format."""

from fractions import Fraction
import re


# Named sizes are landscape, square-pixel canvases. Explicit WxH keeps its order.
SIZES = {
    "480p": (854, 480),
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "2160p": (3840, 2160),
    "4k": (3840, 2160),
    "4k uhd": (3840, 2160),
    "dci 2k": (2048, 1080),
    "dci 4k": (4096, 2160),
    "4320p": (7680, 4320),
    "8k": (7680, 4320),
}

# Conventional decimal labels. An explicit fraction always keeps its exact value.
BROADCAST_RATES = {
    Fraction(label): Fraction(nominal * 1000, 1001)
    for label, nominal in (
        ("23.976", 24), ("23.98", 24), ("29.97", 30),
        ("47.952", 48), ("59.94", 60), ("119.88", 120),
    )
}


def frame_rate(value):
    if type(value) not in (int, float, str):
        raise ValueError("fps must be a positive number or a fraction such as '60000/1001'")
    raw = str(value).strip()
    try:
        fps = Fraction(raw)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"Invalid fps: {value!r}") from exc
    if "/" not in raw:
        fps = BROADCAST_RATES.get(fps, fps)
    if fps <= 0 or max(fps.numerator, fps.denominator) > 2**31 - 1:
        raise ValueError("fps must be positive with a numerator and denominator that fit in 32 bits")
    return fps


def canvas_size(data):
    size = None
    if "resolution" in data:
        value = data["resolution"]
        if not isinstance(value, str):
            raise ValueError("resolution must be a size such as '4K' or '2160x3840'")
        label = " ".join(value.lower().split())
        size = SIZES.get(label)
        if size is None:
            match = re.fullmatch(r"([0-9]+)\s*[x×]\s*([0-9]+)", label)
            if not match:
                raise ValueError(f"Unknown resolution {value!r}; specify width and height in pixels")
            size = tuple(map(int, match.groups()))
    if "width" in data or "height" in data:
        explicit = (data.get("width"), data.get("height"))
        if not all(type(d) is int for d in explicit):
            raise ValueError("width and height must both be given as integers")
        if size is not None and size != explicit:
            raise ValueError("resolution disagrees with width and height")
        size = explicit
    if size is None or not all(d >= 2 and d % 2 == 0 for d in size):
        raise ValueError("Provide a resolution or two positive even pixel dimensions")
    return size


def read_video_spec(data):
    width, height = canvas_size(data)
    return width, height, frame_rate(data["fps"])

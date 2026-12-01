"""DOSBox configuration generator for fast, deterministic pure-vision runs.

Replaces the slow 10,000-cycle default with configurable high-cycle or ``max``
DOSBox execution while preserving crisp 320x200 nearest-neighbor output
(``output=openglnb``) and reliable mouse targeting (``autolock=false``).
"""
from __future__ import annotations

from pathlib import Path
from typing import Union


def build_dosbox_config(
    base_config: Union[str, Path],
    output_path: Union[str, Path],
    *,
    cycles: str = "max",
    output: str = "surface",
    frameskip: int = 0,
    mute_audio: bool = True,
) -> Path:
    """Write a derived DOSBox config tuned for fast, crisp vision automation.

    Uses ``output=surface`` by default so background ``PrintWindow`` capture
    receives crisp ``normal2x`` pixel buffers without OpenGL blank frames.
    """
    text = Path(base_config).read_text(encoding="utf-8", errors="ignore")
    overrides = {
        "output": str(output),
        "autolock": "false",
        "cycles": str(cycles),
        "frameskip": str(int(frameskip)),
    }
    if mute_audio:
        overrides["nosound"] = "true"

    lines = text.splitlines()
    out: list[str] = []
    section = ""
    seen: set[str] = set()
    section_keys = {
        "sdl": ("output", "autolock"),
        "render": ("frameskip",),
        "cpu": ("cycles",),
        "mixer": ("nosound",),
    }

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            # Flush any missing overrides for the previous section.
            for key in section_keys.get(section, ()):
                if key in overrides and key not in seen:
                    out.append(f"{key}={overrides[key]}")
                    seen.add(key)
            section = stripped[1:-1].strip().lower()
            out.append(line)
            continue
        if "=" in stripped and not stripped.startswith("#"):
            k = stripped.split("=", 1)[0].strip().lower()
            if k in overrides and k in section_keys.get(section, ()):
                out.append(f"{k}={overrides[k]}")
                seen.add(k)
                continue
        out.append(line)

    for key in section_keys.get(section, ()):
        if key in overrides and key not in seen:
            out.append(f"{key}={overrides[key]}")
            seen.add(key)

    # Append any sections not present in base_config.
    for sec, keys in section_keys.items():
        missing = [k for k in keys if k in overrides and k not in seen]
        if missing:
            out.append(f"\n[{sec}]")
            for k in missing:
                out.append(f"{k}={overrides[k]}")
                seen.add(k)

    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    return dest

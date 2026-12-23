"""Render a fresh deterministic Rust unit test from validated Kani bytes."""

import hashlib
import json

from .kani_concrete import concrete_values
from .kani_options import harness_name


def render_playback(name: str, groups: tuple[tuple[int, ...], ...]) -> str:
    harness = harness_name(name)
    values = concrete_values([list(group) for group in groups])
    key = hashlib.sha256(json.dumps([harness, values], separators=(",", ":")).encode("ascii")).hexdigest()[:16]
    rows = [f"        vec![{', '.join(map(str, group))}]," for group in values]
    return "\n".join([
        "#[test]",
        f"fn refutal_kani_replay_{key}() {{",
        "    let concrete_vals: Vec<Vec<u8>> = vec![",
        *rows,
        "    ];",
        f"    kani::concrete_playback_run(concrete_vals, {harness});",
        "}",
        "",
    ])

"""Split a plain-text play script (Gutenberg style) into citable scenes."""
from __future__ import annotations

import re
from dataclasses import dataclass

ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7}


@dataclass
class Scene:
    id: str
    label: str
    act: int
    number: int
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "act": self.act,
            "number": self.number,
            "words": self.words,
            "text": self.text,
        }


_ACT_RE = re.compile(r"^(ACT\s+[IVX]+)\s*$")
_SCENE_RE = re.compile(r"^(SCENE\s+[IVX]+\.\s*.*?)\s*$")
_CHORUS_RE = re.compile(r"^\s*Enter Chorus\.\s*$")


def parse_play(raw: str, title_prefix: str = "") -> tuple[str, list[Scene]]:
    """Return (clean_title_block, scenes). Scene ids look like A1S1, PROLOGUE, A2CHORUS."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = text.lstrip("\ufeff")
    # Trim Gutenberg boilerplate if present.
    for marker in ("*** START OF", "***START OF"):
        if marker in text:
            text = text.split(marker, 1)[1].split("\n", 1)[1]
    for marker in ("*** END OF", "***END OF"):
        if marker in text:
            text = text.split(marker, 1)[0]

    lines = text.split("\n")
    blocks: list[tuple[str, str, int, int, list[str]]] = []
    current = None  # (id, label, act, number, lines)
    act = 0
    scene_no = 0
    preface: list[str] = []
    for line in lines:
        a = _ACT_RE.match(line.strip())
        if a:
            if current:
                blocks.append(current)
                current = None
            act = ROMAN.get(a.group(1).split()[1], act)
            scene_no = 0
            continue
        s = _SCENE_RE.match(line.strip())
        if s and act:
            if current:
                blocks.append(current)
            scene_no += 1
            sid = f"A{act}S{scene_no}"
            current = (sid, f"ACT {_to_roman(act)} · SCENE {_to_roman(scene_no)}", act, scene_no, [])
            current[4].append(line.strip())
            continue
        stripped = line.strip()
        if stripped == "THE PROLOGUE" and not blocks and not current:
            current = ("PROLOGUE", "PROLOGUE", 0, 0, [])
            continue
        if stripped.startswith("ACT ") and not stripped[4:].strip("IVX"):
            continue
        if _CHORUS_RE.match(line) and act:
            # Standalone chorus before a scene: attach as its own block.
            if current:
                blocks.append(current)
                current = None
            continue
        if current:
            current[4].append(line)
        elif not blocks:
            preface.append(line)

    if current:
        blocks.append(current)

    scenes: list[Scene] = []
    for sid, label, a, n, body in blocks:
        body_text = "\n".join(body).strip()
        body_text = re.sub(r"\n{3,}", "\n\n", body_text)
        if len(body_text.split()) < 5:
            continue
        scenes.append(Scene(id=sid, label=label, act=a, number=n, text=body_text))

    title = title_prefix or next((l.strip() for l in preface if l.strip()), "Untitled")
    return title, scenes


def _to_roman(n: int) -> str:
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, r in vals:
        while n >= v:
            out += r
            n -= v
    return out


def render_full_script(scenes: list[Scene]) -> str:
    """The complete script with stable scene ids, in reading order."""
    parts = []
    for sc in scenes:
        parts.append(f"### [{sc.id}] {sc.label}\n{sc.text}")
    return "\n\n".join(parts)

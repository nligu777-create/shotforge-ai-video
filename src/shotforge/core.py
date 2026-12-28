"""ShotForge core: compile and preflight-check AI video prompts.

Zero dependencies. The checker is deliberately opinionated: a generated
clip fails most often not because the adjectives were wrong, but because
nothing readable happens, the timeline has holes, or the subject drifts.
ShotForge scores those failure modes *before* you spend generation quota.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

# Soft prompt budgets are editable defaults, NOT official platform limits.
# Platforms change limits without notice; verify on the platform you use.
MODEL_PROFILES = {
    "seedance": {"label": "Seedance (CapCut / Dreamina)", "soft_char_budget": 4000,
                 "style": "timeline-first; state each beat with explicit seconds; strong first/last-frame anchoring"},
    "kling": {"label": "Kling", "soft_char_budget": 2500,
              "style": "subject + movement + scene + camera; keep one main action per shot"},
    "veo": {"label": "Veo", "soft_char_budget": 3000,
            "style": "cinematic paragraph; dialogue in quotes; describe audio explicitly"},
    "runway": {"label": "Runway Gen-4", "soft_char_budget": 1000,
               "style": "short, concrete, camera-led; avoid negative phrasing, state what IS present"},
    "pixverse": {"label": "PixVerse", "soft_char_budget": 2000,
                 "style": "clear subject and motion verbs; first/last frame supported on some tiers"},
    "hailuo": {"label": "Hailuo (MiniMax)", "soft_char_budget": 2000,
               "style": "bracketed camera commands like [Pan left] work well"},
    "wan": {"label": "Wan", "soft_char_budget": 2500,
            "style": "detailed scene + motion; benefits from explicit physics and contact points"},
    "generic": {"label": "Generic video model", "soft_char_budget": 2500,
                "style": "subject, scene, timed action beats, camera, light, consistency locks"},
}

ACTION_VERBS = {
    "run", "runs", "jump", "jumps", "strike", "strikes", "hit", "hits", "grab", "grabs",
    "throw", "throws", "catch", "catches", "turn", "turns", "spin", "spins", "fall", "falls",
    "rise", "rises", "open", "opens", "close", "closes", "push", "pushes", "pull", "pulls",
    "fire", "fires", "explode", "explodes", "crash", "crashes", "splash", "splashes",
    "pour", "pours", "lift", "lifts", "drop", "drops", "slide", "slides", "roll", "rolls",
    "wave", "waves", "nod", "nods", "smile", "smiles", "walk", "walks", "drive", "drives",
    "fly", "flies", "dive", "dives", "kick", "kicks", "punch", "punches", "block", "blocks",
    "charge", "charges", "retreat", "retreats", "advance", "advances", "dodge", "dodges",
    "land", "lands", "launch", "launches", "shatter", "shatters", "bend", "bends",
    "rock", "rocks", "settle", "settles", "expand", "expands", "rotate", "rotates",
    "recoil", "recoils", "track", "tracks", "lift", "lower", "lowers", "raise", "raises",
}

STATIC_FILLER = {"beautiful", "stunning", "epic", "cinematic", "amazing", "breathtaking",
                 "masterpiece", "8k", "ultra-detailed", "gorgeous", "majestic"}


@dataclass
class Finding:
    severity: str  # "error" | "warn" | "tip"
    code: str
    message: str
    deduction: int = 0


@dataclass
class Report:
    score: int
    findings: list = field(default_factory=list)

    @property
    def verdict(self) -> str:
        if any(f.severity == "error" for f in self.findings):
            return "DO NOT GENERATE - fix errors first"
        if self.score >= 90:
            return "READY - probe one generation"
        if self.score >= 80:
            return "USABLE - minor fixes recommended"
        if self.score >= 70:
            return "RISKY - expect re-rolls"
        return "DO NOT GENERATE - rework the shot"

    def to_dict(self):
        return {"score": self.score, "verdict": self.verdict,
                "findings": [vars(f) for f in self.findings]}


def load_shot(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _beats(shot: dict) -> list:
    return sorted(shot.get("beats", []), key=lambda b: float(b.get("start", 0)))


def compile_prompt(shot: dict) -> str:
    """Compile a structured shot brief into a model-ready prompt."""
    model = MODEL_PROFILES.get(str(shot.get("model", "generic")).lower(), MODEL_PROFILES["generic"])
    duration = shot.get("duration", 5)
    lines = []
    header = f"{shot.get('subject', '').strip()}"
    if shot.get("scene"):
        header += f", in {shot['scene'].strip()}"
    if shot.get("style"):
        header += f". {shot['style'].strip()}"
    lines.append(header.strip(" .") + ".")
    lines.append(f"Duration {duration}s, aspect ratio {shot.get('aspect_ratio', '9:16')}.")
    if shot.get("camera"):
        lines.append(f"Camera: {shot['camera'].strip()}.")
    lines.append("Action timeline (every second must contain a readable action):")
    for b in _beats(shot):
        seg = f"[{float(b['start']):.1f}s-{float(b['end']):.1f}s] {b.get('action', '').strip()}"
        if b.get("contact"):
            seg += f" Contact point: {b['contact'].strip()}."
        if b.get("reaction"):
            seg += f" Reaction: {b['reaction'].strip()}."
        if b.get("camera"):
            seg += f" Camera: {b['camera'].strip()}."
        if b.get("end_state"):
            seg += f" Ends with: {b['end_state'].strip()}."
        lines.append(seg)
    locks = [x.strip() for x in shot.get("consistency_locks", []) if str(x).strip()]
    if locks:
        lines.append("Consistency locks (never drift): " + "; ".join(locks) + ".")
    if shot.get("lighting"):
        lines.append(f"Lighting: {shot['lighting'].strip()}.")
    if shot.get("audio"):
        lines.append(f"Audio: {shot['audio'].strip()}.")
    negatives = [x.strip() for x in shot.get("negative", []) if str(x).strip()]
    if negatives:
        lines.append("Avoid: " + ", ".join(negatives) + ".")
    lines.append(f"(Profile note for {model['label']}: {model['style']}.)")
    return "\n".join(lines)


def check_shot(shot: dict) -> Report:
    findings: list[Finding] = []
    score = 100

    def add(sev, code, msg, ded):
        nonlocal score
        findings.append(Finding(sev, code, msg, ded))
        score -= ded

    duration = float(shot.get("duration", 0) or 0)
    if duration <= 0:
        add("error", "no-duration", "duration is missing or zero", 20)
        duration = 5.0
    for key, label, ded in [("subject", "subject", 12), ("scene", "scene", 8),
                            ("camera", "camera direction", 8), ("style", "visual style", 5)]:
        if not str(shot.get(key, "")).strip():
            add("error" if key == "subject" else "warn", f"no-{key}",
                f"{label} is empty - the model will invent it", ded)

    beats = _beats(shot)
    if not beats:
        add("error", "no-beats",
            "no timed action beats - this is how you get a moving GIF instead of a video", 30)
    else:
        # Timeline coverage: gaps and overlaps
        cursor = 0.0
        for b in beats:
            start, end = float(b.get("start", 0)), float(b.get("end", 0))
            if end <= start:
                add("error", "bad-beat-range", f"beat {start}-{end}s has end <= start", 10)
            if start > cursor + 0.05:
                add("warn", "timeline-gap",
                    f"gap {cursor:.1f}s-{start:.1f}s: nothing is directed to happen", 6)
            if start < cursor - 0.05:
                add("warn", "timeline-overlap",
                    f"beat starting {start:.1f}s overlaps previous beat ending {cursor:.1f}s", 4)
            cursor = max(cursor, end)
        if cursor < duration - 0.05:
            add("warn", "timeline-short",
                f"beats end at {cursor:.1f}s but duration is {duration:.1f}s - tail will drift or freeze", 6)
        if cursor > duration + 0.05:
            add("error", "timeline-overrun",
                f"beats run to {cursor:.1f}s beyond the {duration:.1f}s clip", 10)

        # Action density: at least one directed beat per ~2 seconds
        density = len(beats) / max(duration, 0.1)
        if density < 0.4:
            add("warn", "low-action-density",
                f"{len(beats)} beat(s) in {duration:.0f}s - micro-drift risk; aim for a readable action every 1-2s", 10)

        for i, b in enumerate(beats, 1):
            action = str(b.get("action", "")).strip()
            words = {w.strip(".,;:!?()[]").lower() for w in action.split()}
            if not action:
                add("error", "empty-action", f"beat {i} has no action", 8)
                continue
            if not (words & ACTION_VERBS):
                add("warn", "no-action-verb",
                    f"beat {i} has no concrete action verb: \"{action[:60]}\"", 5)
            filler = words & STATIC_FILLER
            if filler:
                add("tip", "static-filler",
                    f"beat {i} spends words on static filler {sorted(filler)} - trade them for verbs, direction, contact", 2)
            if not str(b.get("contact", "")).strip():
                add("tip", "no-contact",
                    f"beat {i} names no contact point - impacts read as fake without one", 3)
            if not str(b.get("end_state", "")).strip():
                add("tip", "no-end-state",
                    f"beat {i} has no end state - the next beat starts from nowhere", 3)

    locks = [x for x in shot.get("consistency_locks", []) if str(x).strip()]
    if len(locks) < 2:
        add("warn", "weak-locks",
            "fewer than 2 consistency locks - costume/face/prop drift is likely; lock identity, outfit, palette", 8)
    if not [x for x in shot.get("negative", []) if str(x).strip()]:
        add("tip", "no-negative", "no negative constraints (extra fingers, morphing, text, watermark...)", 3)
    if not str(shot.get("first_frame", "")).strip() and not str(shot.get("last_frame", "")).strip():
        add("tip", "no-frame-anchors",
            "no first/last frame anchor described - text-only generation drifts most", 4)

    prompt = compile_prompt(shot)
    profile = MODEL_PROFILES.get(str(shot.get("model", "generic")).lower(), MODEL_PROFILES["generic"])
    budget = profile["soft_char_budget"]
    if len(prompt) > budget:
        add("warn", "over-budget",
            f"compiled prompt is {len(prompt)} chars, over the {budget}-char soft budget for "
            f"{profile['label']} (editable default, verify platform limit) - trim style words before action words", 6)
    action_chars = sum(len(str(b.get(k, ""))) for b in beats for k in ("action", "contact", "reaction"))
    if beats and len(prompt) and action_chars / len(prompt) < 0.25:
        add("warn", "action-share-low",
            "motion text (action+contact+reaction) is under 25% of the prompt - static description is crowding out motion", 6)

    return Report(score=max(0, min(100, score)), findings=findings)

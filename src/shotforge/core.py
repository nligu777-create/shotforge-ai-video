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

# Chinese platform names creators actually type -> canonical profile key
MODEL_ALIASES = {
    "即梦": "seedance", "jimeng": "seedance", "capcut": "seedance", "剪映": "seedance",
    "可灵": "kling", "keling": "kling",
    "海螺": "hailuo", "minimax": "hailuo",
    "通义万相": "wan", "万相": "wan", "wanxiang": "wan",
    "veo3": "veo", "runway-gen4": "runway", "gen4": "runway",
}


def resolve_model(name) -> str:
    key = str(name or "generic").strip().lower()
    return MODEL_ALIASES.get(key, key if key in MODEL_PROFILES else "generic")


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
    "pinch", "pinches", "hold", "holds", "sprint", "sprints", "leap", "leaps",
    "rip", "rips", "flip", "flips", "stir", "stirs", "skid", "skids", "draw", "draws",
    "rock", "rocks", "settle", "settles", "expand", "expands", "rotate", "rotates",
    "recoil", "recoils", "track", "tracks", "lift", "lower", "lowers", "raise", "raises",
}

STATIC_FILLER = {"beautiful", "stunning", "epic", "cinematic", "amazing", "breathtaking",
                 "masterpiece", "8k", "ultra-detailed", "gorgeous", "majestic"}

# Camera movement is counted separately from subject action (v0.2.2, thanks
# @0xaigod on X): a fast pan across a crowd is one camera move, not a crowded
# beat. Camera-only verbs never count as subject actions; ambiguous verbs
# (track/rotate/push/pull/slide) count as camera only in camera context -
# "camera tracks her" is camera, "she rotates" is subject action.
CAMERA_ONLY_VERBS = {
    "pan": "pan", "pans": "pan", "panning": "pan",
    "tilt": "tilt", "tilts": "tilt", "tilting": "tilt",
    "dolly": "dolly", "dollies": "dolly",
    "zoom": "zoom", "zooms": "zoom", "zooming": "zoom",
    "orbit": "orbit", "orbits": "orbit", "orbiting": "orbit",
    "crane": "crane", "cranes": "crane",
    "tracking": "track",
}
CAMERA_AMBIGUOUS_VERBS = {
    "track": "track", "tracks": "track",
    "rotate": "rotate", "rotates": "rotate", "rotating": "rotate",
    "push": "push", "pushes": "push", "pushing": "push",
    "pull": "pull", "pulls": "pull", "pulling": "pull",
    "slide": "slide", "slides": "slide", "sliding": "slide",
}
CAMERA_SUBJECTS = {"camera", "lens", "shot"}


def _tokens(text: str) -> list:
    return [w.strip(".,;:!?()[]") for w in str(text).lower().replace("-", " ").split()
            if w.strip(".,;:!?()[]")]


def _split_verbs(action: str, camera_field: str = ""):
    """Return (subject action verbs, camera moves) for one beat.

    The dedicated camera field never counts toward subject crowding; its
    moves are returned separately so compound camera moves can be flagged.
    """
    tokens = _tokens(action)
    subject, camera_moves = set(), set()
    for i, tok in enumerate(tokens):
        if tok in CAMERA_ONLY_VERBS:
            camera_moves.add(CAMERA_ONLY_VERBS[tok])
        elif tok in CAMERA_AMBIGUOUS_VERBS and any(
                t in CAMERA_SUBJECTS for t in tokens[max(0, i - 3):i]):
            camera_moves.add(CAMERA_AMBIGUOUS_VERBS[tok])
        elif tok in ACTION_VERBS:
            subject.add(tok)
    for tok in _tokens(camera_field):
        if tok in CAMERA_ONLY_VERBS:
            camera_moves.add(CAMERA_ONLY_VERBS[tok])
        elif tok in CAMERA_AMBIGUOUS_VERBS:
            camera_moves.add(CAMERA_AMBIGUOUS_VERBS[tok])
    return subject, camera_moves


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


LABELS = {
    "en": {"duration": "Duration {d}s, aspect ratio {a}.", "camera": "Camera: {v}.",
           "timeline": "Action timeline (every second must contain a readable action):",
           "contact": "Contact point", "reaction": "Reaction", "ends": "Ends with",
           "locks": "Consistency locks (never drift): ", "lighting": "Lighting: {v}.",
           "audio": "Audio: {v}.", "avoid": "Avoid: "},
    "zh": {"duration": "时长 {d} 秒，画幅 {a}。", "camera": "镜头：{v}。",
           "timeline": "动作时间轴（每一秒都要有可读动作）：",
           "contact": "接触点", "reaction": "反应", "ends": "结束状态",
           "locks": "一致性锁（禁止漂移）：", "lighting": "光线：{v}。",
           "audio": "声音：{v}。", "avoid": "避免："},
}


def compile_prompt(shot: dict, lang: str = "en") -> str:
    """Compile a structured shot brief into a model-ready prompt (en/zh labels)."""
    L = LABELS.get(lang, LABELS["en"])
    model = MODEL_PROFILES[resolve_model(shot.get("model", "generic"))]
    duration = shot.get("duration", 5)
    lines = []
    header = f"{shot.get('subject', '').strip()}"
    if shot.get("scene"):
        header += f", in {shot['scene'].strip()}"
    if shot.get("style"):
        header += f". {shot['style'].strip()}"
    lines.append(header.strip(" .") + ".")
    lines.append(L["duration"].format(d=duration, a=shot.get("aspect_ratio", "9:16")))
    if shot.get("camera"):
        lines.append(L["camera"].format(v=shot["camera"].strip()))
    lines.append(L["timeline"])
    for b in _beats(shot):
        seg = f"[{float(b['start']):.1f}s-{float(b['end']):.1f}s] {b.get('action', '').strip()}"
        if b.get("contact"):
            seg += f" {L['contact']}: {b['contact'].strip()}."
        if b.get("reaction"):
            seg += f" {L['reaction']}: {b['reaction'].strip()}."
        if b.get("camera"):
            seg += f" {L['camera'].format(v=b['camera'].strip())}"
        if b.get("end_state"):
            seg += f" {L['ends']}: {b['end_state'].strip()}."
        lines.append(seg)
    locks = [x.strip() for x in shot.get("consistency_locks", []) if str(x).strip()]
    if locks:
        lines.append(L["locks"] + "; ".join(locks) + ".")
    if shot.get("lighting"):
        lines.append(L["lighting"].format(v=shot["lighting"].strip()))
    if shot.get("audio"):
        lines.append(L["audio"].format(v=shot["audio"].strip()))
    negatives = [x.strip() for x in shot.get("negative", []) if str(x).strip()]
    if negatives:
        lines.append(L["avoid"] + ", ".join(negatives) + ".")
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
            subject_verbs, camera_moves = _split_verbs(action, b.get("camera", ""))
            if not subject_verbs:
                add("warn", "no-action-verb",
                    f"beat {i} has no concrete subject action verb: \"{action[:60]}\" "
                    "(camera movement alone does not count)", 5)
            if len(subject_verbs) >= 4:
                add("warn", "crowded-beat",
                    f"beat {i} packs {len(subject_verbs)} subject actions into one beat "
                    "(camera movement counted separately) - busy scenes fall apart here; "
                    "split it so each beat carries one readable action", 4)
            if len(camera_moves) >= 2:
                add("tip", "compound-camera-move",
                    f"beat {i} stacks {len(camera_moves)} camera moves "
                    f"({', '.join(sorted(camera_moves))}) in one beat - one move per beat "
                    "reads cleaner; split or drop one", 2)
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

    # Knowledge-base rules: empty adjectives and missing scale anchors
    style_words = {w.strip(".,;:!?()[]").lower()
                   for w in (str(shot.get("style", "")) + " " + str(shot.get("subject", ""))).split()}
    empty_adj = style_words & {"cinematic", "epic", "masterpiece", "8k", "ultra-detailed"}
    if len(empty_adj) >= 2:
        add("tip", "empty-adjectives",
            f"style leans on empty adjectives {sorted(empty_adj)} - trade them for physical "
            "detail: material history, named light sources, frozen palette (knowledge-base §1)", 2)
    scene_text = (str(shot.get("scene", "")) + " " + str(shot.get("subject", ""))).lower()
    giant_words = {"giant", "colossal", "towering", "massive", "kaiju", "mech", "titan"}
    anchor_words = {"meter", "metre", "feet", "story", "stories", "human", "people",
                    "building", "tower", "car", "tree", "doorway", "railing"}
    if (set(scene_text.split()) & giant_words) and not (set(scene_text.replace("-", " ").split()) & anchor_words):
        add("tip", "no-scale-anchor",
            "giant subject with no scale anchor - add a number and known-size references "
            "(people, buildings, railings) or it reads as an action figure (knowledge-base §1)", 3)

    locks = [x for x in shot.get("consistency_locks", []) if str(x).strip()]
    if len(locks) < 2:
        add("warn", "weak-locks",
            "fewer than 2 consistency locks - costume/face/prop drift is likely; lock identity, outfit, palette", 8)
    if not [x for x in shot.get("negative", []) if str(x).strip()]:
        add("tip", "no-negative", "no negative constraints (extra fingers, morphing, text, watermark...)", 3)
    first = str(shot.get("first_frame", "")).strip()
    last = str(shot.get("last_frame", "")).strip()
    if not first and not last:
        add("tip", "no-frame-anchors",
            "no first/last frame anchor described - text-only generation drifts most", 4)
    elif not first or not last:
        add("tip", "one-frame-anchor",
            "only one frame anchor described - first+last together lock the motion arc", 2)
    elif first.lower() == last.lower():
        add("warn", "identical-anchors",
            "first and last frame anchors are identical - the model has nowhere to move to", 6)

    prompt = compile_prompt(shot)
    profile = MODEL_PROFILES[resolve_model(shot.get("model", "generic"))]
    budget = profile["soft_char_budget"]
    if len(prompt) > budget:
        add("warn", "over-budget",
            f"compiled prompt is {len(prompt)} chars, over the {budget}-char soft budget for "
            f"{profile['label']} (editable default, verify platform limit) - trim style words before action words", 6)
    action_chars = sum(len(str(b.get(k, ""))) for b in beats for k in ("action", "contact", "reaction"))
    if beats and len(prompt) and action_chars / len(prompt) < 0.20:
        add("warn", "action-share-low",
            "motion text (action+contact+reaction) is under 20% of the prompt - static description is crowding out motion", 6)

    return Report(score=max(0, min(100, score)), findings=findings)

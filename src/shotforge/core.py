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


# --- Scene mode (v0.4): multi-shot continuity across cuts -------------------

def is_scene(data: dict) -> bool:
    return isinstance(data.get("shots"), list) and bool(data["shots"])


def check_scene(scene: dict) -> Report:
    """Check a multi-shot scene: every shot plus continuity across cuts.

    Continuity rules come from the knowledge base (storyboard causality):
    identity locks must survive every cut, destruction/state persists,
    geography is established once and the axis never teleports.
    """
    shots = scene.get("shots", [])
    findings: list = []
    score = 100

    def add(sev, code, msg, ded):
        nonlocal score
        findings.append(Finding(sev, code, msg, ded))
        score -= ded

    if not shots:
        add("error", "no-shots", "scene has no shots", 40)
        return Report(max(score, 0), findings)

    shared_locks = [str(x).strip().lower() for x in scene.get("consistency_locks", []) if str(x).strip()]
    if len(shared_locks) < 2:
        add("warn", "weak-scene-locks",
            "scene-level consistency_locks missing or thin - identity will drift across cuts; "
            "lock character, outfit and palette once at scene level", 8)
    if not str(scene.get("geography", "")).strip():
        add("tip", "no-geography",
            "no scene geography - establish positions, distance and obstacles before the action, "
            "or cuts will teleport subjects across the axis", 3)

    subjects = []
    total = 0.0
    for i, shot in enumerate(shots, 1):
        merged = dict(shot)
        merged.setdefault("consistency_locks", scene.get("consistency_locks", []))
        merged.setdefault("model", scene.get("model", "generic"))
        rep = check_shot(merged)
        total += float(shot.get("duration", 0) or 0)
        subjects.append(str(shot.get("subject", "")).strip().lower())
        for f in rep.findings:
            add(f.severity, f"shot{i}-{f.code}", f"shot {i}: {f.message}", f.deduction)
        # a shot that redefines locks must keep the shared ones
        own = [str(x).strip().lower() for x in shot.get("consistency_locks", []) if str(x).strip()]
        if own and shared_locks and not set(shared_locks) <= set(own):
            add("warn", f"shot{i}-lock-drift",
                f"shot {i} redefines consistency locks and drops scene locks - "
                "the character will change across this cut", 6)
        if i > 1 and not str(shots[i - 2].get("beats", [{}])[-1].get("end_state", "")).strip() \
                if shots[i - 2].get("beats") else False:
            add("tip", f"shot{i}-cut-continuity",
                f"shot {i-1} has no end state - shot {i} starts from nowhere; "
                "state persists across cuts (damage, dust, position)", 3)

    if len(set(s for s in subjects if s)) > 1 and not scene.get("allow_subject_change"):
        add("tip", "subject-change",
            "subject text changes between shots - if it is the same character, keep the "
            "wording identical and let locks carry identity; set allow_subject_change to silence", 3)
    target = scene.get("target_duration")
    if target and abs(total - float(target)) > 0.5:
        add("warn", "scene-duration",
            f"shots total {total:.1f}s but target_duration is {target}s", 5)
    return Report(max(score, 0), findings)


def compile_scene(scene: dict, lang: str = "en") -> str:
    """Compile every shot in a scene, scene locks injected into each."""
    parts = []
    title = scene.get("title", "Untitled scene")
    total = sum(float(s.get("duration", 0) or 0) for s in scene.get("shots", []))
    parts.append(f"# {title} — {len(scene.get('shots', []))} shots, {total:.0f}s total")
    if scene.get("geography"):
        parts.append(f"Geography (never teleport across the axis): {scene['geography']}")
    for i, shot in enumerate(scene.get("shots", []), 1):
        merged = dict(shot)
        merged.setdefault("consistency_locks", scene.get("consistency_locks", []))
        merged.setdefault("model", scene.get("model", "generic"))
        parts.append(f"\n## Shot {i} ({shot.get('duration', '?')}s)")
        parts.append(compile_prompt(merged, lang=lang))
    return "\n".join(parts)

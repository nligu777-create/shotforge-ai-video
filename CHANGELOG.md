# Changelog

## 0.4.0 — 2027-01-01
- Scene mode: multi-shot JSON (`shots: [...]`) with continuity checks across
  cuts — scene locks surviving every shot, lock-drift detection, geography /
  axis, subject-change, cut continuity, total vs target duration.
  `check` and `compile` auto-detect scene files. Example:
  examples/scene-product-ad.json.

## 0.3.0 — 2026-12-30
- Knowledge base (docs/knowledge-base.md, EN/中文）: texture seven layers,
  storyboard causality, motion density & contact, consistency anchors,
  probe-first workflow, failure lessons — distilled from real generations.
- New checks from the knowledge base: empty-adjectives, no-scale-anchor.

## 0.2.2 — 2026-12-30
- Camera movement counted separately from subject action in the crowded-beat
  check: a fast pan/track across a crowd is one camera move, not subject
  crowding (the dedicated camera field never counted; camera verbs written
  into the action text, e.g. "camera tracks her", no longer false-positive).
  Ambiguous verbs still count as subject action without camera context
  ("she rotates"). Two or more camera moves stacked in one beat now get their
  own `compound-camera-move` tip. Browser demo brought to parity — it was
  missing the crowded-beat check entirely. 14 unit tests.
  (Thanks @0xaigod on X for the false-positive question.)

## 0.2.1 — 2026-12-30
- Crowded-beat check: a beat packing 4+ actions is flagged — busy scenes are
  where action density falls apart (thanks @0xaigod on X for the stress case).

## 0.2.0 — 2026-12-29
- Chinese model aliases: 可灵/即梦/剪映/海螺/通义万相 (and pinyin) resolve to
  Kling/Seedance/Hailuo/Wan profiles.
- `compile --lang zh` bilingual prompt labels for domestic platforms.
- First/last-frame anchor checks: missing, single, and identical anchors.
- Three new preset briefs scoring 100: UGC unboxing, anime action, food ad.
- Wider action-verb vocabulary; motion-share threshold tuned to 20%.
- 10 unit tests.

## 0.1.0 — 2026-12-28
- First public release.
- Shot brief JSON format: subject/scene/style/camera, first/last frame,
  consistency locks, negatives, timed action beats.
- Prompt compiler with per-model profiles (Seedance, Kling, Veo, Runway,
  PixVerse, Hailuo, Wan, generic).
- Preflight checker (0–100): timeline gaps/overlaps/overrun, action density,
  action verbs, contact points, end states, consistency locks, static filler,
  motion share, soft prompt budget. Non-zero exit below `--min-score` for CI.
- Browser demo (GitHub Pages), agent `SKILL.md`, four example briefs,
  zero-dependency Python CLI with tests.

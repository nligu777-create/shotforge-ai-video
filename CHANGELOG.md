# Changelog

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

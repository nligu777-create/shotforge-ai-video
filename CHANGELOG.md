# Changelog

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

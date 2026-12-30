---
name: shotforge-ai-video
description: Compile and preflight-check AI video generation prompts (Seedance, Kling, Veo, Runway, PixVerse, Hailuo, Wan). Use before any text-to-video or image-to-video generation to build a timed action timeline, consistency locks and a 0-100 readiness score, so quota is never spent on GIF-like, drifting or low-action shots.
---

# ShotForge — AI video prompt preflight

## When to use
Before generating any AI video clip, when writing or reviewing a video prompt,
or when a generated clip came back as micro-drift / morphing / fake impacts.

## Workflow (do not skip steps)
1. **Brief first.** Write the shot as structured data, not prose: subject, scene,
   style, camera, duration, aspect ratio, first frame, last frame.
2. **Timed beats.** Split the full duration into beats with no gaps or overlaps.
   Every beat needs: a concrete action verb + direction, a contact point, a
   reaction, and an end state the next beat starts from. Aim for a readable
   action every 1–2 seconds. If a beat has no verb, it is not a beat.
3. **Consistency locks.** At least two: identity/face, outfit/prop, palette,
   background geography. State what must never drift.
4. **Negatives.** Extra fingers/limbs, morphing, text, watermark, outfit change.
5. **Preflight score.** Run the checker and obey the verdict:
   `PYTHONPATH=src python3 -m shotforge check <shot.json>`
   - 90+ READY: probe exactly one generation, then judge motion by eye.
   - 80–89 USABLE: fix the listed items if cheap, then probe.
   - 70–79 RISKY / <70 / any error: do NOT generate. Rework the brief.
6. **Compile, don't hand-write.** `python3 -m shotforge compile <shot.json>`
   produces the model-ready prompt with the timeline intact.
7. **Post-mortem failures.** When a clip fails, name which check predicted it
   (or which check is missing) before re-rolling. Never re-roll the same
   prompt hoping for luck; change one variable per iteration.

## Hard rules
- Static filler ("beautiful epic cinematic masterpiece 8k") never substitutes
  for verbs, direction, contact points and timing.
- A start pose must physically contain the movement that follows it.
- One probe tests the route's ceiling. If fixing one variable breaks another
  twice in a row, switch model/route instead of re-prompting.
- Model prompt budgets are editable defaults, not official limits; verify
  limits on the platform before a large batch.
- Generation quota is spent only after the preflight gate passes.

Before writing beats, read docs/knowledge-base.md: texture seven layers, causality rounds, contact points, scale anchors, probe-first routing.

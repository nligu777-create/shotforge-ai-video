# ShotForge 🎬

**AI video prompt compiler & preflight checker — catch GIF-like, drifting, low-action shots *before* you spend generation quota.**

[![tests](https://github.com/nligu777-create/shotforge-ai-video/actions/workflows/test.yml/badge.svg)](https://github.com/nligu777-create/shotforge-ai-video/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)

**▶ [Try the web demo](https://nligu777-create.github.io/shotforge-ai-video/)** — no sign-up, runs in your browser.
**中文说明在下方 ↓**

---

## What it catches 一眼看懂

A vague brief scores 37 and gets blocked before it burns quota:

```text
$ shotforge check bad-brief.json
Score: 37/100  -  DO NOT GENERATE - fix errors first
  ! [no-scene] scene is empty - the model will invent it (-8)
  ✗ [no-beats] no timed action beats - this is how you get a moving GIF instead of a video (-30)
  · [empty-adjectives] style leans on ['8k','cinematic','epic','masterpiece'] - trade them for physical detail (-2)
  ! [weak-locks] fewer than 2 consistency locks - costume/face/prop drift is likely (-8)
```

The same shot written as timed beats with contact points, anchors and locks scores 100.
One blocked re-roll pays for the check: text preflight is nearly free, a failed render costs the whole quota.

## The problem

Most failed AI video generations don't fail because the adjectives were wrong.
They fail because:

- **Nothing readable happens** — a pretty subject micro-drifts for 5 seconds. That's a moving GIF, not a video.
- **The timeline has holes** — you directed 0–2s and 4–5s; the model improvises (and freezes) in between.
- **Impacts have no contact point** — punches, splashes and collisions read as fake.
- **The subject drifts** — face, outfit, logo and palette morph because nothing was locked.
- **Static filler crowds out motion** — "beautiful epic cinematic masterpiece 8k" spends your prompt budget on zero verbs.

ShotForge turns a structured shot brief into a timed, action-dense prompt, then scores it against exactly these failure modes — so you fix the shot on paper instead of burning quota on re-rolls.

## Quick start

### Web demo
Open the [demo](https://nligu777-create.github.io/shotforge-ai-video/), edit the brief, copy the compiled prompt into Seedance / Kling / Veo / Runway / PixVerse / Hailuo / Wan.

### CLI (zero dependencies)

```bash
git clone https://github.com/nligu777-create/shotforge-ai-video
cd shotforge-ai-video

PYTHONPATH=src python3 -m shotforge check   examples/product-ad.json
PYTHONPATH=src python3 -m shotforge compile examples/product-ad.json
PYTHONPATH=src python3 -m shotforge models
```

```text
$ shotforge check examples/bad-example.json
Score: 39/100  -  DO NOT GENERATE - fix errors first
  ! [no-scene] scene is empty - the model will invent it (-8)
  ✗ [no-beats] no timed action beats - this is how you get a moving GIF instead of a video (-30)
  ...
```

`check` exits non-zero below `--min-score` (default 80), so it drops straight into CI or a generation pipeline as a **quota gate**.

### As an agent skill
[`SKILL.md`](SKILL.md) teaches Claude Code / Codex / Cursor-style agents the same workflow: brief → timed beats → preflight score → only then generate.

## Shot brief format

```json
{
  "model": "seedance", "duration": 5, "aspect_ratio": "9:16",
  "subject": "a single white-and-red running shoe",
  "scene": "a wet black studio floor with a shallow sheet of water",
  "style": "photorealistic product film, palette of black, white, red",
  "camera": "low tracking shot at floor level, slight handheld lag",
  "first_frame": "shoe suspended above still water",
  "last_frame": "shoe resting in rippling water, logo facing camera",
  "consistency_locks": ["same shoe model in every frame", "no second shoe appears"],
  "negative": ["extra shoes", "warped logo", "text", "watermark"],
  "beats": [
    {"start": 0, "end": 1.2,
     "action": "the shoe drops and strikes the water toe-first",
     "contact": "toe cap breaks the water sheet",
     "reaction": "a crown splash rises around the toe",
     "end_state": "shoe half-submerged, splash at peak"}
  ]
}
```

More ready-to-run briefs: [product ad](examples/product-ad.json) · [short drama](examples/short-drama.json) · [sci-fi battle](examples/sci-fi-battle.json) · [UGC unboxing](examples/ugc-unboxing.json) · [anime action](examples/anime-action.json) · [food ad](examples/food-ad.json) · [intentionally bad](examples/bad-example.json)

Chinese platform names work as model values — `"model": "可灵"`, `"即梦"`, `"海螺"`, `"通义万相"` — and `compile --lang zh` emits Chinese-labelled prompts for domestic platforms.

## What the checker scores

| Check | Why it matters |
|---|---|
| Timeline gaps / overlaps / overrun | Undirected seconds freeze or drift |
| Action density (≥1 beat / ~2s) | The GIF test: readable action every second |
| Concrete action verbs per beat | "is beautiful" is not an action |
| Contact point + reaction + end state | Causal, physical, continuous motion |
| ≥2 consistency locks | Face / outfit / prop / palette drift |
| First/last frame anchors | Text-only generation drifts most |
| Static-filler words | Budget spent on adjectives instead of verbs |
| Motion share of prompt | Description crowding out action |
| Model soft prompt budget | Trim style words before action words |

Verdicts: **90+ READY** (probe one generation) · **80–89 USABLE** · **70–79 RISKY** · **<70 or any error: DO NOT GENERATE**.

> Model prompt budgets in ShotForge are **editable defaults, not official platform limits**. Platforms change limits without notice — verify on the platform you use, and PRs with sourced updates are welcome.

## Scene mode 多镜场景模式 (v0.4)

One JSON, many shots, continuity enforced across cuts: scene-level identity
locks must survive every shot, geography keeps subjects from teleporting
across the axis, end states carry damage/dust/position into the next shot.

```bash
shotforge check examples/scene-product-ad.json
shotforge compile examples/scene-product-ad.json
```

## Knowledge base 知识库

[docs/knowledge-base.md](docs/knowledge-base.md) — texture seven layers,
storyboard causality, contact physics, consistency anchors, probe-first
workflow and failure lessons, distilled from real generations (EN/中文）.
The checker rules come from this document.

## Roadmap

- [ ] v0.2 — first/last-frame image checklist + anchor-pose vs action-trajectory check
- [x] v0.2 — bilingual (EN/中文） prompt output, Chinese model aliases （可灵 / 即梦 / 海螺 / 通义万相）, 3 new presets (UGC / anime / food), first/last-frame anchor checks
- [ ] v0.4 — shot-list mode: multi-shot scenes with continuity locks across cuts
- [ ] v0.5 — failure post-mortem template: log re-rolls, learn which check predicted them
- [ ] Community preset library (product, drama, UGC, anime, sports…)

## Contributing

New model profiles, preset briefs, checker rules with a failing example, and translations are all welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). If ShotForge saved you one wasted generation, a ⭐ **star** helps other creators find it.

---

## 中文说明

**ShotForge 是一个 AI 视频提示词编译器 + 生成前检查器**，支持 Seedance（即梦/CapCut）、可灵 Kling、Veo、Runway、PixVerse、海螺 Hailuo、通义万相等模型。

它解决的不是「形容词不够高级」，而是生成失败最常见的五个原因：

1. **没动作**——主体微动 5 秒，那是动图不是视频；
2. **时间轴有空档**——没导演的秒数模型会自己乱演或冻住；
3. **没有接触点**——打击、水花、碰撞没有接触点就显得假；
4. **造型漂移**——脸、服装、logo、色板没锁定就会变；
5. **静态废词占预算**——「绝美史诗电影级 8K」一个动词都没有。

用法：打开[在线演示](https://nligu777-create.github.io/shotforge-ai-video/)填分镜简报，一键编译出带逐秒动作时间轴的提示词并得到 0–100 预检分；或用零依赖 CLI 把 `check` 接进你的生成流水线当**额度闸门**——分数不够就不生成，先改分镜再烧额度。

90+ 可以探针生成一条；80–89 可用；70–79 大概率要重抽；<70 或有硬错误，先别生成。

如果它帮你省下哪怕一次废片额度，点个 ⭐ Star 能让更多创作者找到它。模型字数预算是可编辑默认值、不是官方上限，请以各平台实际为准，欢迎带来源的 PR 更新。

## License

[MIT](LICENSE)

## Sister tools 姊妹工具

- [ClipCost](https://github.com/nligu777-create/clipcost-ai-video) — AI video cost calculator incl. re-rolls
- [BeatSplit](https://github.com/nligu777-create/beatsplit-ai-video) — per-second beat splitter & timeline validator
- [AnchorSheet](https://github.com/nligu777-create/anchorsheet-ai-video) — character consistency anchor-sheet generator

# AI Video Knowledge Base / AI 视频知识库

Distilled from hundreds of real generations and failure post-mortems.
从数百次真实生成和失败复盘里提炼，只留可核查的规则，不留空形容词。

## 1. Texture: seven physical layers / 质感七层

Empty adjectives ("cinematic, epic, 8K, masterpiece") make models render
clean, evenly lit plastic. Replace each with a physical answer:

1. **Camera** — position + focal feel (telephoto/wide/macro) + what the frame crops.
2. **Scale anchors** — a number plus known-size references (people, railings,
   buildings) and a blurred foreground occluder. No anchor = action figure.
3. **Material history** — base material + damage type + coating state +
   micro traces. Never bare "golden armor": aged gold, dents, soot in the
   grooves, edges polished bright, paint peeling to bare metal.
4. **Environment interaction** — rain hissing off hot plates, steam blasting
   from a grille. Weather must react with the subject, not backdrop it.
5. **Light discipline** — "lit strictly by ..." a named list of at most 3
   sources, each with color and position. Dark areas stay dark.
6. **Frozen palette** — main color, light color, environment color, one accent.
   Saturation lives in the light, not everywhere.
7. **Render + imperfections** — engine feel and named flaws (micro-scratches,
   shallow focus), never resolution slogans alone.

质感七层：镜头层（机位+焦段+框住部位）、尺度锚点（数字+参照物+前景虚化）、
材质历史（基材+损伤+涂装状态+微观痕迹）、环境交互（雨打热钢板嘶嘶作响）、
光源纪律（strictly by 锁死≤3 个光源）、色板冻结（主色/光色/环境色/点缀色）、
渲染瑕疵（写引擎感和具体瑕疵，不写 8K 口号）。

## 2. Storyboard: causality, not a slideshow / 分镜因果

- Every action answers: what force caused it, what force it passes on.
  A charge's momentum → the shield shifts → the wind-up pause → the launch
  trajectory and landing damage. Floating jumps and hits with no reaction
  are causality breaks.
- Fight rounds are complete: attack (readable) → block (contact + load visible)
  → wind-up (counter telegraphed) → release (payoff with consequences).
- Contact points are written dead: what hits where, which hand, which plate.
- Destruction relays in physical order and persists: scrape → windows break
  one by one → wall sheds → dust hangs, and the broken building stays broken.
- Reveal in order: partial before full (a head around the corner before the
  whole beast); the reveal position also teaches the geography.
- Geography first: establish positions, distance and obstacles before the
  fight; never teleport across the axis.
- Camera is a witness, not a god: handheld reactions lag half a beat behind
  the event, whip with overshoot, then settle. Telephoto compression for
  giants; wide only to teach geography.
- End on aftermath, not victory poses: dust still hanging over the street.

分镜铁律：动作因果链、攻防蓄发完整回合、接触点写死、破坏接力且留存、
揭示先局部后全貌、地理先行不跳轴、镜头是滞后半拍的目击者、长焦压缩、
收尾拍余韵不拍胜利姿势。

## 3. Motion: density and contact / 动作密度与接触

- A micro-drift with dust and light effects is a moving GIF, not a video.
  Every second needs one large readable action: start → peak → settle.
- Contact physics is the hardest to preflight: gripping, foot plants, weight
  transfer. Force a contact point + reaction into every beat.
- Busy scenes collapse first: one beat, one readable action. Four or more
  actions in a beat gets flagged (crowded-beat check).
- Camera moves are not subject actions; count them separately, and stacking
  two camera moves in one beat usually reads as drift.

每秒一个大可读动作（起→峰→收）；接触物理最难预检，每拍强制接触点+反应；
忙场景先崩，一拍一动作；镜头运动与主体动作分开计数。

## 4. Consistency: anchors before quota / 一致性锚点

- Lock the look with images first: first/middle/last frames, character
  multi-view on plain background, scene plates from several angles.
  Text-only generation drifts most; identical first/last anchors give the
  model nowhere to move.
- Edit an approved anchor to make variants; never regenerate the hero
  from text alone and expect the same face/armor.
- Old versions are reference only. Feeding a superseded frame as an anchor
  re-imports the flaws you already rejected.

先锚图后额度：首中尾帧+人物多视图纯色背景+场景多机位；变体从批准锚图编辑；
旧版只作参考，不当锚图喂回。

## 5. Workflow: probe, then scale / 探针先行

- One cheap probe tests the route's ceiling. If fixing one variable breaks
  another (whack-a-mole scores), the route is capped — switch routes instead
  of re-prompting and burning quota.
- Match tool capability to the shot's hardest requirement: body mechanics
  and contact need a true video model with frame control; image-animation
  routes cannot be prompted into physics.
- Preflight in text is nearly free; a failed render costs the whole quota.
  That asymmetry is the entire reason ShotForge exists.

一探针测路线天花板，打地鼠式分数说明路线封顶，换路线不重抽；
工具能力对齐镜头最难要求；文本预检几乎免费，失败渲染烧整条额度。

## 6. Failure lessons / 失败教训

- Swords become light beams, armor gets brighter and cleaner as fights go
  on: models drift toward clean hero shots. Counter with material-history
  locks and negative prompts naming the drift.
- Two reference images are not first/last-frame control on platforms without
  real keyframe slots; the model borrows composition, not the endpoint.
- Prompt length is not quality: motion timeline first (≥50% of the prompt),
  static adjectives last. A filled character budget of filler crowds out
  the action it was meant to describe.

剑变光束、甲越打越亮是模型向干净英雄镜头漂移的通病，用材质历史锁+负面词对冲；
双参考图≠真首尾帧；提示词长度≠质量，动作时间轴优先占一半以上。

# Contributing to ShotForge

Thanks for helping creators waste less generation quota.

## Welcome contributions
- **Model profiles** — new models or corrected prompt budgets. Cite a source
  (official docs / platform UI) and date; budgets are defaults, not gospel.
- **Preset shot briefs** — add `examples/<name>.json` that scores 90+ and
  teaches one technique (product, drama, UGC, anime, sports, food…).
- **Checker rules** — every new rule needs a failing example in tests and a
  one-line "why this predicts a failed generation".
- **Translations** — README / demo UI. Keep the verdict scale identical.

## Ground rules
- Zero runtime dependencies for the CLI. Python 3.9+.
- No copyrighted characters, logos or franchise material in examples.
- No claims about platform limits without a source and date.
- Run tests before opening a PR:
  `python3 -m unittest discover -s tests -v`
- One change per PR; describe which failure mode it prevents.

## Reporting a failed generation
Open an issue with: model + tier, the shot brief JSON, the preflight score,
and what actually went wrong in the clip. That is exactly the data that makes
the checker smarter.

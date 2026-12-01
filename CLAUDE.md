# Notes for AI agents

This repository hosts several documentation sets (WavePro, Wave, Aqua, Blue API). This file only adds rules for **Wave** (`docs/wave/`).

- **Before editing anything under `docs/wave/`, read the Wave user guide rules:** `.claude/skills/user-docs/SKILL.md` in alphauslabs/wave-apps (the skill `/user-docs` when working there). The article-to-feature map is `coverage.yaml` in the same folder.
- **PRs for Wave articles target `wave-next`, not `main`.** `main` is published immediately; `wave-next` is merged into `main` when the Wave app is released (`.github/workflows/promote-wave.yml`).
- Write comments in config files and scripts (YAML, workflows, Python, shell) in English.
- Other directories (WavePro, Aqua, Blue API): no rules here; follow their owners.

---

Wave の記事（`docs/wave/`）を直す前に、alphauslabs/wave-apps の `.claude/skills/user-docs/SKILL.md` を読む。PR の base は `main` ではなく `wave-next`。

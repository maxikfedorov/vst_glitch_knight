# Pull Request

## What changed

<!-- A short, factual summary. Link the issue with "Closes #123" when applicable. -->

## Type of change

- [ ] DSP / audio behaviour
- [ ] UI / visualisation
- [ ] Processor, parameters or presets
- [ ] Build, CI or tooling
- [ ] Installer / release packaging
- [ ] Documentation / media only

## Engineering invariants

- [ ] `processBlock` remains allocation-free and lock-free.
- [ ] New non-linearities obey the **Zero-Point Law** (silence sweep below `−120 dBFS`).
- [ ] Feedback loops stay below unity gain; `NaN`/`Inf`/denormals are guarded.
- [ ] Parameter IDs in `docs/PARAMETER_REGISTRY.md` are unchanged (or the registry is updated in this PR).
- [ ] Mode/Order switches use the warm-slot + complementary crossfade path.
- [ ] No changes inside `user/`; no build artifacts or `.venv` committed.

## Validation

<!-- Paste the commands you ran and their PASS/FAIL result. -->

```text
# Linux headless gates
./build_linux/gk_cli ...

# Windows cross-build (if applicable)
cmake --build build_win --target GlitchKnight_VST3 GlitchKnight_Standalone
```

| Gate | Result |
| :--- | :--- |
| Null Test | <!-- PASS / N/A --> |
| Silence Sweep | <!-- PASS / N/A --> |
| Clickless switching | <!-- PASS / N/A --> |
| Feedback torture | <!-- PASS / N/A --> |
| Multi-SR × multi-block | <!-- PASS / N/A --> |
| UI pixel audit | <!-- PASS / N/A --> |

## Screenshots / audio

<!-- Required for UI changes. Numerical JSON/PASS evidence preferred over images. -->

## Checklist

- [ ] Commit messages follow Conventional Commits.
- [ ] Documentation (`README.md`, `CHANGELOG.md`, reports) reflects the change.
- [ ] I have read `AGENTS.md` and stayed inside my area of responsibility.

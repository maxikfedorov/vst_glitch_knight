# TODO — GLITCH KNIGHT by FEDOROV

Источник истины по продукту и DSP/UI: `docs/MANIFEST.md`.
Регламент разработки: `AGENTS.md`, `docs/PLUGIN_PLAYBOOK.md`.

Легенда статусов: `[ ]` не начато · `[~]` в работе · `[x]` готово · `[!]` блокер.

---

## Итерация 1A — RFC / аудит окружения / EDA (текущая)
- [x] Аудит WSL2, нативного тулчейна и MinGW-w64 posix.
- [x] Проверка Wine, NSIS, PowerShell, Windows per-user VST3 пути.
- [x] Изолированный `.venv`, `requirements.txt`, `bootstrap_env.sh`, `.gitignore`.
- [x] Числовой CV-аудит `user/assets/` + inspection sheet + JSON.
- [x] Числовой аудио-аудит `user/samples/` + dashboard + JSON.
- [x] Черновой реестр APVTS-параметров и RFC для 1B.
- [x] Отчёт `docs/reports/iter_1A_report.md`.

## Итерация 1B — Каркас, APVTS, цифровой ноль, сборка VST3
- [x] Инициализировать `external/JUCE` (тег `7.0.12`), toolchain MinGW posix.
- [x] CMake-таргеты: `gk_dsp`, `GlitchKnightAssets`, `gk_ui`, `GlitchKnight_VST3`, `GlitchKnight_Standalone`, `gk_cli`, `gk_ui_snapshot`.
- [x] Завести полный `ParameterLayout` (CORE/ADV/SYS) и POD `ParameterSnapshot`.
- [x] Реализовать `processBlock` как прозрачный pass-through (байпас = цифровой ноль).
- [x] `gk_cli`: WAV I/O, `--param`, `--sweep`, JSON-метрики; `Null Test` = PASS.
- [x] `gk_ui_snapshot`: offscreen-рендер состояний (front/advanced) без DAW.
- [x] Linux-сборка CLI/snapshot; кросс-сборка Windows VST3/Standalone (`-static`, strip, exports).
- [x] Проверить отсутствие зависимостей от MinGW DLL через `objdump -p`.

## Итерация 2 — MVP звука: все органы лицевой панели
- [ ] Stage 0: DC-blocker, Input Trim, Input Gate, DI-Brain (BPF 150 Hz–4 kHz, Fast/Slow env).
- [ ] Stage 1 Temporal Core: SIEGE freeze/stutter, drift, tape-stop, thru-duck, xfade, ZC-snap.
- [ ] Stage 2 Mutator: 5 архетипов (SCREAM/CYBER/SHARD/FORGE/VEIL) в базовом виде.
- [ ] Stage 3 Amp-Prep: PURGE HPF/LPF/mid-focus/pick-tap, Safety Cage, soft limiter.
- [ ] 7 CORE-контролов + 2 футсвича на лицевой панели, Global Mix/Output.
- [ ] Автотесты: Null, Silence Sweep, Clickless, Dead-Control, Multi-SR.

## Итерация 3 — Advanced-шторка, визуализатор, пресеты, MIDI
- [ ] 5 вкладок Advanced (Input/Brain, Temporal, Mutator, Amp-Prep, Routing/MIDI).
- [ ] `Alchemical Signal Scroll` (векторный визуализатор, минимальный CPU).
- [ ] Preset browser, `Undo/Redo`, `A > B`, Mix Lock, Save / Save As.
- [ ] MIDI: CC-learn, Note Follow для FORGE, канал/диапазон.
- [ ] Lock-free телеметрия (`std::atomic`) для LED/визуализатора.

## Итерация 4 — DSP-закалка и антиалиасинг
- [ ] 2x/4x/8x oversampling там, где нужен Zero-Fizz (сатурация/Crush).
- [ ] Калибровка петель: small-signal gain 0.94–0.985, feedback decay corridor.
- [ ] Karplus-Strong FORGE: точная настройка по MIDI, демпфирование, tanh в петле.
- [ ] Де-алиасинг и борьба с ультразвуковым «песком» > 8 kHz.
- [ ] CPU: fastTanh/Pade, SIMD, Zero-Idle Hibernation; RTF < 1.0 на целевом CPU.
- [ ] Torture: импульс при max WRATH/DECAY/feedback, NaN/Inf guard, потолок −0.1 dBFS.

## Итерация 5 — UI-полировка и HiDPI
- [ ] `SpriteMipCache` (64…256 px), калибровка оптических центров, LED-гало.
- [ ] Жёсткая фиксация окна, дискретные масштабы 85–150%, отсутствие двойного transform.
- [ ] Числовой UI Pixel Audit: 0.00 px drift, коллизии текста, круглые spotlight-вырезы.
- [ ] Сводный `visual_summary_collage.png` для Заказчика.
- [ ] Tooltips, About, PointingHandCursor, hover, double-click reset.

## Итерация 6 — Релиз и упаковка
- [ ] NSIS installer (x64), Standalone + ярлык, uninstaller, per-user/system deploy.
- [ ] Portable ZIP + `SHA256SUMS.txt`, `CHANGELOG.md`, аннотированный тег `v1.0.0`.
- [ ] `README.md` (EN, витрина), `LICENSE` (GPLv3), финальный деплой в Ableton Live.
- [ ] Финальный прогон полной матрицы автотестов и отчёт `iter_6_report.md`.

---

## Сквозной бэклог (кандидаты после MVP)
- [ ] A/B-морфинг состояния педали (интерполяция всех параметров).
- [ ] Пресеты с тегами и поиском.
- [ ] Дополнительные Drift Shape и Mutator-морфы по фидбеку Заказчика.
- [ ] Синтетический 4x12 IR + Amp-in-the-Loop proxy как постоянный CI-стенд.
- [ ] Опциональный стерео-spread только для клина/синтов (по умолчанию mono).

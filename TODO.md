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

## Итерация 2A — RFC и Python-прототип DSP Foundation
- [x] Ревизия реестра: 53 APVTS-параметра, дублей/мёртвых контролов нет.
- [x] Stage 0 + DI-Brain: калибровка STRIKE/TAIL/ENVELOPE на 4 DI, инвариантность к уровню.
- [x] Stage 1 SIEGE: ring buffer, Lagrange-4, Hann 3 ms, ZC-snap, 4 drift-режима, duck и feedback.
- [x] Stage 3 PURGE: макро-кривые HPF/LPF/Mid, Pick-Tap, Pre-Sat 1x/2x/4x, Safety Limiter.
- [x] Python-прототип и дашборды в `docs/reports/iter_2A_plots/`.
- [x] Отчёт `docs/reports/iter_2A_report.md`.

## Итерация 2B — DSP Foundation в C++20 (Stage 0, Brain, SIEGE, PURGE)
- [ ] `InputStage`: DC-blocker 20 Hz, Input Trim, Input Gate 0.5 ms + гистерезис 6 dB, headroom guard.
- [ ] `DiBrain`: BPF 150 Hz–4 kHz, Fast/Slow env, STRIKE/TAIL/ENVELOPE, level-independent калибровка.
- [ ] `TemporalCore`: ring buffer 2^N до 192 kHz, Lagrange-4, Hann xfade 3 ms, ZC-snap, 4 drift-режима.
- [ ] `TemporalCore`: THRU/Duck по Envelope, feedback ≤ 0.96 с DC/LPF/tanh, engage fade 5 ms.
- [ ] `AmpPrepStage`: PURGE HPF/LPF/Mid-Focus, Pick-Tap, Pre-Sat (2x oversampling), ручные ADV-параметры.
- [ ] `SafetyLimiter`: knee 0.80, ceiling −0.1 dBFS, NaN/Inf flush, denormal guard.
- [ ] `ParamSmoother`: 15 ms уровни/микс, 40–70 ms частоты/время; кроссфейд CORE_ENGAGE 5–10 ms.
- [ ] Глобальные SYS_MIX / SYS_OUTPUT и mono/stereo контракт (wet mono, dry stereo).
- [ ] `gk_cli`: `--event <sec>:<PARAM_ID>=<VALUE>` (повторяемый) и `--bpm <float>`.
- [ ] Автотесты 2B: Null, Silence Sweep, Clickless Engage/SIEGE, Feedback Torture, Multi-SR/Block, CPU RTF.
- [ ] Обновить Windows VST3/Standalone и передеплоить в `C:\Program Files\Common Files\VST3`.

## Итерация 3A — RFC и Python-прототип Stage 2 (Harmonic Mutator)
- [ ] SCREAM: двухголовый pitch shifter 18–25 ms, cosine xfade, 7 ступеней + micro cents.
- [ ] CYBER: RingMod + квадратурный FreqShift + Bit/SR Reducer, MIDI-трекинг.
- [ ] SHARD: комб/резонатор 1.5–25 ms с демпфированием.
- [ ] FORGE: Karplus-Strong `T = 1/f_note`, E1–E4, tanh + DC внутри петли.
- [ ] VEIL: расстроенный tape-comb, мягкий лоу-фай, микро-выпадения.
- [ ] Python-калибровка на 4 DI + reamp_proxy, дашборды и JSON.

## Итерация 3B — Stage 2 в C++20 и DSP-закалка
- [ ] `HarmonicMutator` + 5 архетипов, `CORE_WRATH`/`CORE_DISCORD`/`CORE_ORDER` оживают.
- [ ] Beatless hard switch: прогрев слота + линейный кроссфейд 15–20 ms.
- [ ] 2x/4x oversampling для сатурации/Crush, anti-alias floor > 8 kHz.
- [ ] Калибровка петель 0.94–0.985, feedback decay corridor, Karplus-Strong по MIDI.
- [ ] CPU: fastTanh/Pade, SIMD, Zero-Idle Hibernation; RTF < 1.0.
- [ ] Torture: max WRATH/DECAY/feedback, NaN/Inf guard, потолок −0.1 dBFS.

## Итерация 4A/4B — Лицевая панель и базовый UX
- [ ] 7 CORE-контролов + 2 футсвича, LED, Global Mix/Output.
- [ ] `SpriteMipCache` 64–256 px, калибровка оптических центров.
- [ ] Жёсткая фиксация окна, дискретные масштабы 85–150 %.
- [ ] Preset browser, `Undo/Redo`, `A > B`, Mix Lock, Save / Save As.
- [ ] UI Pixel Audit: 0.00 px drift, коллизии текста, круглые spotlight-вырезы.

## Итерация 5A/5B — Advanced-шторка, визуализатор, MIDI
- [ ] 5 вкладок Advanced (Input/Brain, Temporal, Mutator, Amp-Prep, Routing/MIDI).
- [ ] `Alchemical Signal Scroll` (векторный визуализатор, минимальный CPU).
- [ ] MIDI: CC-learn, Note Follow для FORGE, канал/диапазон.
- [ ] Lock-free телеметрия (`std::atomic`) для LED/визуализатора.
- [ ] Tooltips, About, PointingHandCursor, hover, double-click reset.

## Итерация 6 — Релиз и упаковка
- [ ] NSIS installer (x64), Standalone + ярлык, uninstaller, per-user/system deploy.
- [ ] `moduleinfo.json` и финальная проверка в Ableton Live.
- [ ] Portable ZIP + `SHA256SUMS.txt`, `CHANGELOG.md`, аннотированный тег `v1.0.0`.
- [ ] `README.md` (EN, витрина), `LICENSE` (GPLv3).
- [ ] Финальный прогон полной матрицы автотестов и отчёт `iter_6_report.md`.

---

## Сквозной бэклог (кандидаты после MVP)
- [ ] A/B-морфинг состояния педали (интерполяция всех параметров).
- [ ] Пресеты с тегами и поиском.
- [ ] Дополнительные Drift Shape и Mutator-морфы по фидбеку Заказчика.
- [ ] Синтетический 4x12 IR + Amp-in-the-Loop proxy как постоянный CI-стенд.
- [ ] Опциональный стерео-spread только для клина/синтов (по умолчанию mono).

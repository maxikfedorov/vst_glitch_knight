# TODO — GLITCH KNIGHT by FEDOROV

Источник истины по продукту и DSP/UI: `docs/MANIFEST.md`.
Регламент разработки: `AGENTS.md`, `docs/PLUGIN_PLAYBOOK.md`.

Легенда статусов: `[ ]` не начато · `[~]` в работе · `[x]` готово · `[!]` блокер.

---

## Итерация 1A — RFC / аудит окружения / EDA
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
- [x] `InputStage`: DC-blocker 20 Hz, Input Trim, Input Gate 0.5 ms + гистерезис 6 dB, headroom guard.
- [x] `DiBrain`: BPF 150 Hz–4 kHz, Fast/Slow env, STRIKE/TAIL/ENVELOPE, level-independent калибровка.
- [x] `TemporalCore`: ring buffer 2^N до 192 kHz, Lagrange-4, Hann xfade 3 ms, ZC-snap, 4 drift-режима.
- [x] `TemporalCore`: THRU/Duck по Envelope, feedback ≤ 0.96 с DC/LPF/tanh, engage fade 5 ms.
- [x] `AmpPrepStage`: PURGE HPF/LPF/Mid-Focus, Pick-Tap, Pre-Sat (2x oversampling), ручные ADV-параметры.
- [x] `SafetyLimiter`: knee 0.80, ceiling −0.1 dBFS, NaN/Inf flush, denormal guard.
- [x] `ParamSmoother`: 15 ms уровни/микс, 40–70 ms частоты/время; кроссфейд CORE_ENGAGE 5–10 ms.
- [x] Глобальные SYS_MIX / SYS_OUTPUT и mono/stereo контракт (wet mono, dry stereo).
- [x] `gk_cli`: `--event <sec>:<PARAM_ID>=<VALUE>` (повторяемый) и `--bpm <float>`.
- [x] Автотесты 2B: Null, Silence Sweep, Clickless Engage/SIEGE, Feedback Torture, Multi-SR/Block, CPU RTF.
- [x] Обновить Windows VST3/Standalone и передеплоить в `C:\Program Files\Common Files\VST3`.

## Итерация 3A — RFC и Python-прототип Stage 2 (Harmonic Mutator)
- [x] SCREAM: двухголовый pitch shifter, адаптивное окно 20–60 ms, cosine xfade, 7 ступеней + micro cents.
- [x] CYBER: RingMod + квадратурный FreqShift (4+4 IIR allpass) + Bit/SR Reducer.
- [x] SHARD: комб/резонатор 1.5–25 ms, random packets + 2 ms smoothing.
- [x] FORGE: Karplus-Strong `T = 1/f_note`, E1–E4, tanh + DC внутри петли; аналитическая калибровка ≤5.8 цента.
- [x] VEIL: расстроенный tape-comb, мягкий лоу-фай, микро-выпадения.
- [x] Python-калибровка на 4 DI + reamp_proxy, дашборды и JSON (9/9 гейтов PASS).
- [x] Clickless switching (warmup 18 ms + linear 20 ms), `ADV_SIGNAL_ORDER`, mono-safe `ADV_STEREO_SPREAD`.

## Итерация 3B — Stage 2 в C++20 и DSP-закалка
- [x] `PitchShifter`: two-head ring delay, Lagrange-4, raised-cosine xfade,
      adaptive window 20–60 ms, per-sample ratio smoothing (stepped 5 ms / smooth 28 ms).
- [x] `HilbertFreqShifter`: 4+4 IIR allpass quadrature, `i*cos + q*sin` up-shift,
      `RingMod ↔ FreqShift` morph; PURGE LPF handles >8 kHz images.
- [x] `CombResonator`: 1.5–25 ms + E1–E4 (24.3 ms), damping LPF + DC + tanh,
      analytic loop-delay correction (damping phase delay only), feedback ≤ 0.985.
- [x] `BitCrusher`: 4–16 bit, 1–64× fractional S/H + soft reconstruction, crush mix.
- [x] `HarmonicMutator`: 5 archetypes + 2-slot warm-up / linear 20 ms crossfade.
- [x] `StereoSpreader`: M/S with HP side, `L+R = 2M` exact mono compatibility.
- [x] `ADV_SIGNAL_ORDER`: Temporal→Mutator ↔ Mutator→Temporal, 20 ms crossfade.
- [x] Все 19 оживающих параметров: `CORE_WRATH`, `CORE_DISCORD`, `CORE_ORDER`,
      `SYS_MIDI_CHANNEL`, 10×ADV III, 5×ADV V.
- [x] Stage 2 на нативном SR (решение 3A): pitch/crush без доп. oversampling, образ снимается PURGE LPF.
- [x] `gk_cli`: `--midi-note <sec>:<note>:<vel>:<dur>`, `--midi-cc`, `--pitchbend`,
      параметрический MIDI-канал/диапазон/note-follow.
- [x] Dead-Control Audit 53/53 без исключений (включая `ADV_BRAIN_MIDI`).
- [x] CPU: idle-sleep неактивного order-тракта; RTF 0.0193 @ 96 kHz (цель < 0.025).
- [x] Память: 0 аллокаций в `processBlock`; ~6.5 MB из-за двух stateful order-трактов (одобрено).
- [x] Torture: max WRATH/DECAY/feedback, NaN/Inf guard, потолок −0.1 dBFS.
- [x] Windows x64 VST3/Standalone: 0 MinGW DLL, 3 экспорта, deploy в
      `C:\Program Files\Common Files\VST3`, MD5 `8296d2a7…`.
- [x] 6 benchmark scenarios + reamp в `data/iter_3B/`, дашборды и отчёт `iter_3B`.

## Итерация 3C — DSP Mastering: 3 RED FLAGS и научные апгрейды
- [x] `HilbertFreqShifter`: 4+4 Niemitalo (`z^-2`) + 6+6 набор для 192 кГц,
      фазово-согласованный `RingMod` от `H2(x)`.
- [x] `Allpass Phase Matching`: dry/wet Pre-Sat внутри 2x-блока; Dry-ветка
      `SYS_MIX` через идентичный oversampler; PURGE=0 — истинный bypass.
- [x] `PURGE`: мягкий 6 dB/oct HPF `40..220 Hz`; LPF `18k->5.2k` (обычные) и
      `10k->4.8k` (CYBER/SHARD); in-line динамический Peaking Pick-Tap.
- [x] `BacfDetector`: 1-битная автокорреляция (`std::popcount`, 64-bit words),
      float-уточнение периода, 0 аллокаций.
- [x] `PitchShifter`: BACF-SOLA, phase-locked spacing, fallback на грязное
      фиксированное окно; задержка 44.98 -> 18.2 мс, EMS warble 0.247 -> 0.010.
- [x] `TemporalCore`: pitch-locked короткий freeze + адаптивный Hann-xfade.
- [x] `CombResonator`: Thiran allpass 1-го порядка + 2-секционная дисперсия.
- [x] `BitCrusher`: PolyBLEP S&H (Sharp) / Bezier (Smooth), SVF Images LPF,
      clock jitter.
- [x] `DiBrain`: 4-огибаточный SPL DET + Spectral Tilt защита.
- [x] Per-mode trim в коридоре `<= ±1.5 dB`; skew `CLEAVE`, `SR_REDUCE`,
      `BIT_DEPTH`, `PRE_SAT_DRIVE` (ID/диапазоны не менялись).
- [x] Исправлен блочный баг сглаживания (`ParamSmoother::advance`).
- [x] `validate_iter_3c.py`: базовые гейты 3B + 192 кГц, Audit A/B/C/D/E,
      6 сценариев и сравнение 3B vs 3C.
- [x] Windows x64 VST3/Standalone, `objdump`, деплой и MD5
      (`046ab755…`, системный путь, 0 MinGW DLL).
- [x] Отчёт `docs/reports/iter_3C_report.md`, JSON/графики/коллаж и коммит.

## Итерация 4A/4B — Лицевая панель и базовый UX

### 4A — RFC / CV-калибровка / Python-мокап (Фаза A)
- [x] `src/scripts/calibrate_assets.py`: backdrop 1440×1080, `pedal_body`
      (alpha 253→255, pad 16 px, 1160 px), 5 белых + чёрная крутилка 512×512,
      `sw_center/down/up` 256×256 (nut в `(128,128)`), `fs_base/fs_button` 256×256.
- [x] CV-находка: `bg_gk_v2` содержит запечённые чёрные гнёзда под все контролы
      (5×`r≈37.4`, lever `r≈32`, ORDER `r≈32.8`, FS `r≈54.5`, LED `r≈21.9`)
      и LED-посадочные места; UI-спрайты садятся ровно на них.
- [x] `assets/layout.json`: нормированные + абсолютные координаты, Top Bar,
      `r_lens` и `glow_bound = 3.0*r_lens`, палитра, типографика.
- [x] `src/scripts/render_ui_mockup_4a.py`: mockup 100 %, grid overlay,
      calibration sheet, collage и `ui_rfc_4a_metrics.json`.
- [x] 9/9 метрик PASS: row alignment 0.00 px, wobble 0.323/0.580 px,
      nut drift 0.000 px, 0 коллизий hitbox/label, Top Bar 960 px,
      LED alpha at 3r = 0, assets 2.959 MB ≤ 3.5 MB.
- [x] Отчёт `docs/reports/iter_4A_report.md` и коммит `feat(iter-4a): ...`.

### 4A-rev2 — Полировка макета (по ревью)
- [x] Убраны все статичные подписи с корпуса: `baked_labels: true`, UI-текст `0`.
- [x] Футсвич перекалиброван по `fs_base+button.jpg`: ratio `0.6304`,
      `fs_button` cover `0.90`, press `55 ms / release 90 ms`.
- [x] `ORDER Ø47.6 px`, удалены UI-тики `I..V`; найдены 5 жёлтых кластеров
      `−120.3 / −61.0 / −1.8 / +61.6 / +123.9°`.
- [x] Корпус `612 px @ y=84`, clearance `36 px`, тени `+2/+5`, LED amber/ruby.
- [x] Top Bar `960×48` на 4× холсте, IN/OUT метры, контраст `≥10:1`.
- [x] Отчёт `docs/reports/iter_4A_rev2_report.md` и коммит `chore(iter-4a): ...`.

### 4B — Боевая реализация UI (закрыта)
- [x] `SpriteMipCache` 64/96/128/160/192/256/384/512 px, выбор уровня по
      `getPhysicalPixelScaleFactor()`, async `triggerAsyncUpdate()` вне `paint()`.
- [x] `MedievalLookAndFeel` + встроенные OFL `EBGaramond12-Regular/Bold.ttf`
      (сабсеты 63 840 / 31 180 B, `make_font_subsets.py`), тёмно-золотые
      `PopupMenu`, non-opaque `TooltipWindow`, `PointingHandCursor`.
- [x] `CalibratedKnob`: спрайт + тень `+2/+5`, double-click reset, Shift-fine,
      колесо, компактный readout и контекстные единицы `CORE_DISCORD`.
- [x] `OrderRotarySwitch`: `Ø47.6 px`, 5 точных углов `I..V`
      (`−1.82 / −61.02 / +61.61 / −120.29 / +123.87°`), доворот 60 ms.
- [x] `ToggleSwitch3Way` (`INSTINCT`), `FootswitchButton` (`ENGAGE` latch,
      `SIEGE` momentary/`ADV_SIEGE_LATCH`), `GlowLed` amber/ruby.
- [x] `TopSystemBar`: 15 элементов, Undo/Redo (Volante-глифы), A|B, пресеты
      `< >` + `*`, Save/Shift-SaveAs, ADVANCED-хук, MIX+Lock, OUT, IN/OUT метры,
      меню масштаба/тултипов/MIDI/A↔B/Reset.
- [x] `AboutOverlay` по клику на бренд (v0.4.0, GPLv3, тракт DSP).
- [x] Жёсткая фиксация окна `960×720`; дискретные масштабы 85/100/115/130/150 %.
- [x] `juce::UndoManager`, A/B `ValueTree`, `SYS_MIX_LOCK` вне APVTS,
      `PropertiesFile` для `uiScale`/`tooltips`/`mixLock`.
- [x] 6 заводских пресетов + Init; `.gkpreset` save/load в
      `Documents/Fedorov/GlitchKnight/Presets`; dirty-флаг `*`.
- [x] Lock-free IN/OUT телеметрия из `GlitchKnightEngine` (`std::atomic`).
- [x] `validate_iter_4b.py`: 7/7 гейтов PASS (5 PNG, LED, состояния, Top Bar,
      About, drift, DSP smoke), коллаж и JSON.
- [x] Windows x64 VST3/Standalone, 0 MinGW DLL, 3 экспорта, deploy в
      `C:\Program Files\Common Files\VST3`, MD5 `0b1534da…`.
- [x] Отчёт `docs/reports/iter_4B_report.md` и коммит `feat(iter-4b): ...`.

### 4C — Полировка UI/UX по живому тесту в Ableton (закрыта)
- [x] Исправлена инверсия вращения: JUCE `+theta` = по часовой; белые
      крутилки `-135 / 0 / +135°` для `0.0 / 0.5 / 1.0`, drag вверх = рост.
- [x] `OrderRotarySwitch`: 5 позиций по плате `IV -> II -> I -> III -> V`
      (APVTS `3,1,0,2,4`), клик по сектору и центру, все 5 значений работают.
- [x] Причина «только 2 значений»: `ParameterAttachment` отдаёт
      **денормализованное** значение; все кастомные контролы переведены на
      `convertTo0to1` / `convertFrom0to1`.
- [x] `INSTINCT` — только клик: верх/центр/низ + циклирование, хитбокс
      расширен вправо на запечённые `CONSTANT / TAIL / STRIKE`.
- [x] Футсвич: visual ratio `0.6619`, press `scale 0.955 / dy +1.1 px`,
      стальная подложка — чёрная щель при нажатии отсутствует.
- [x] Полный UTF-8 аудит `src/` (0 нарушений), `fromUTF8` для всех
      не-ASCII; пресеты больше не дают `Â·`.
- [x] Новый UI-шрифт: сабсеты Liberation Sans `UISans-Regular/Bold.ttf`
      (`27 836 / 27 880 B`); Garamond только лого/About-заголовок.
- [x] HiDPI: мипы `>= 2x` для поворачиваемых спрайтов, кэш `pedal_body` /
      `backdrop` в физическом разрешении, `highResamplingQuality` везде.
- [x] `A > B`: общая рамка, три кнопки A / стрелка / B; стрелка в 2 раза
      меньше букв; стрелка меняет направление при активном B.
- [x] Readouts `MIX` / `OUT` с `Double-Click` сбросом и `Shift`-точностью.
- [x] `Mix Lock` — 4×-спрайты `icon_lock_closed/open.png`, глиф ×2 по
      видимому размеру с сохранением паддинга.
- [x] Метры `-48..0 dBFS`, `pow(t,1.45)`, атака 20 мс / спад 280 мс,
      peak-hold 750 мс → 14 dB/s, клип-лампа 1.2 с; подписи по центрам полос.
- [x] `AboutOverlay`: баннер `about_banner.jpg` (18.6 KB), лор, техблок,
      `[ CLOSE ]`, hover-лого с золотым свечением; основной текст крупнее.
- [x] `validate_iter_4c.py`: 6/6 гейтов PASS, 5 ORDER + 3 knob probes
      (err `< 1.6°`), 0 чёрных пикселей под шляпкой футсвича.
- [x] Windows x64 VST3/Standalone, 0 MinGW DLL, 3 экспорта; MD5
      `bb8c1052…`; system-deploy выполнен, MD5 источника и цели совпал.
- [x] Отчёт `docs/reports/iter_4C_report.md` и коммит.

### 4C.2 — Undo/Redo по одному действию
- [x] `state.undoManager` передан во все `ParameterAttachment`
      (крутилки, ORDER, INSTINCT, футсвичи, MIX/OUT).
- [x] `apvts.copyState()` после каждого `endGesture()` — быстрый клик тоже
      становится отдельной транзакцией.
- [x] Исправлен незакрытый жест у футсвича; `--undo-test`: `0.8 → 0.2 → 0.5`.

### 4C.1 — Микроисправления после ревью
- [x] Elision имени пресета: первые символы + `…`, звезда и шеврон не
      перекрываются (текст ≤ `x 464`, зазор `0 px`).
- [x] ORDER: механические барьеры `IV`/`V` без оборота 360°, прямая
      анимация по дуге; тесты `IV −5` и `V +5`.
- [x] Анимация копирования A↔B: золотая искра + свип + подсветка слотов
      (420 ms), кадры `p = 0.25` для A→B и B→A.

## Итерация 5A/5B — Advanced-шторка, визуализатор, MIDI

### 5A — RFC, layout и Python-мокапы (закрыта)
- [x] `assets/advanced_layout.json`: 5 вкладок, **41/41** `ADV_*` +
      `SYS_MIDI_CHANNEL` = 42 отображаемых контрола, 0 дублей/пропусков.
- [x] Геометрия: шторка `x=14, y=348, 932×360`; шапка `34 px`;
      левая колонка `148 px`, центр `434 px`, правая `304 px`; нижний отступ `12 px`.
- [x] Замер запечённых подписей: нижняя кромка `y=334`; зазор до шторки
      **`14 px`** (требование `>= 10`), Top Bar и все 5 ручек вне шторки.
- [x] Spotlight: вуаль `#0D0B09 @ 0.42` на `y=48..348`, круги `r=35`
      (`addEllipse`/even-odd) вокруг `CLEAVE/DECAY`, `WRATH/DISCORD/DECAY`,
      `PURGE`; клики по ручкам не блокируются.
- [x] `build_advanced_layout_5a.py` + `render_advanced_mockup_5a.py`:
      5 мокапов `960×720` (6× supersampling), `scroll_sheet_2x.png`,
      `visual_summary_collage.png`, `ui_rfc_5a_metrics.json`.
- [x] 5 режимов `Alchemical Signal Scroll`: `STRIKE/TAIL/GATE`,
      `RUNIC SEAMS + HANN`, `ORDER SIGIL`, `SPECTRAL SHIELDS`, `CHAMBERS/COMPASS`.
- [x] 11 числовых гейтов PASS: coverage `41/41`, clearance `14 px`,
      collisions `0`, label overflow `0`, contrast `8.34…13.02`,
      scroll distinctness `max IoU 0.079 / max corr 0.117`,
      right-panel fill `304×314`, vertical align `386…700` (все колонки),
      header padding `13/11 px`,
      assets **`3.265 MB`** (`0` новых растров),
      base preserved (Top Bar diff `0.0`, related knobs diff `0.0`).
- [x] Отчёт `docs/reports/iter_5A_report.md`; коммиты `35f2597`, `2b1b07b`,
      `cf73d47` (выравнивание колонок и `6×` превью).

### 5B — Боевая реализация Advanced + MIDI CC Learn (закрыта)
- [x] `AdvancedDrawer`: выезд `220 ms` ease-out-cubic, `Esc`, повторный
      `ADVANCED`, `RESET TAB`, `×`, clip по панели, 5 вкладок.
- [x] `SpotlightOverlay`: even-odd `Path`, круги `r=35`, alpha `0.42`,
      click-through для всех 5 верхних ручек.
- [x] `AdvMiniKnob`, `AdvTogglePill`, `AdvDropdown`, `AdvNoteStepper`,
      `AdvSegmented`, `AdvInfoCard`: `UndoManager`, `copyState`, live readout,
      double-click/Shift-fine/wheel, `LEARN...`, `PURGE_LINK` auto-unlink.
- [x] `AlchemicalScroll` 5 режимов; Scroll III: 5 кликабельных пилюль
      `I..V` и 5 разных сигилов; 30 Hz lock-free телеметрия.
- [x] `MidiCcRouter`: lock-free `array<atomic<int>,128>`, `armLearn`,
      `SYS_MIDI_CHANNEL`, `PropertiesFile` + `ValueTree` персистентность,
      карта не стирается пресетами; right-click на всех 53 параметрах.
- [x] 14 заводских пресетов (`00..13`), 7 новых из RFC 5A; `PURGE_LINK`
      auto-unlink входит в тот же Undo-жест.
- [x] `TopSystemBar`: активный золотой стиль `ADVANCED`, пока шторка открыта.
- [x] `gk_ui_snapshot --iter-5b`, `--cc-learn-test`, `--presets-audit`;
      5 вкладок, 5 ORDER-состояний, unlinked AMP-PREP, масштаб 150%.
- [x] `validate_iter_5b.py`: 12/12 гейтов PASS (UTF-8, closed regression,
      drawer, spotlight, brackets, distinctness, scale, CC, presets, audio,
      DSP, assets).
- [x] `4C` 7/7 и `3C` 14/14 гейтов остаются зелёными.
- [x] Windows x64 VST3/Standalone, 0 MinGW DLL, 3 экспорта; system-deploy
      выполнен в `Program Files`, MD5 сверен, per-user дубль удалён.
- [x] Отчёт `docs/reports/iter_5B_report.md`, коллаж и метрики; коммит `1fa0b46`.

## Итерация 5C — Читаемость UI и дискретный ORDER

### 5C — Legibility + mechanical ORDER (закрыта)
- [x] Аудит и апскейл шрифтов: шапка `17.0/12.0/11.0`, вкладки `13.0/12.8`,
      группы `11.0`, подписи `11.5`, значения `12.2`, бейджи `10.0`,
      дропдауны `12.5`, свитки `12.8/11.0/10.5`.
- [x] `AdvMiniKnob` Ø38 (`rad 19`) с дугой `2.7 px`; карточки переразложены
      без клиппинга, dimmed-состояние читаемо (`#B8A88C`, contrast `7.28:1`).
- [x] `AdvTogglePill` `58×22`, `AdvDropdown` `h=29`, `AdvSegmented` `h=30`
      с двухстрочным выбором; удалена мета-подпись `CHOICE`.
- [x] `TopSystemBar`: иконки крупнее (`0.74`/`0.86`), preset `13.4`,
      A/B `12.5`, `ADVANCED` `12.2`, MIX/OUT `11.0`, метры `10.0`,
      readouts `12.5`, пресет-меню `13.4`.
- [x] ORDER: удалена 60-мс анимация; мгновенный снэп за 0 мс, точность
      `0.000°`; детент `26 px`, колесо `±1`, клик по сектору/центру,
      жёсткие барьеры `IV`/`V`, Undo на каждое переключение.
- [x] Исправлен баг видимости: `addAndMakeVisible()` после `setVisible(false)`
      снова показывал все контролы шторки; карточки чужих вкладок больше
      не перекрывают активную.
- [x] Пресет `09`: `SYS_OUTPUT -6.0 dB`, пик `-2.97 dBFS`, у всех 14
      пресетов `peak <= -2.37 dBFS`.
- [x] `validate_iter_5c.py`: **15/15 PASS**, `legibility_audit` 143 ROI
      (contrast >= 5.5, cap-height >= 8 px, 0 обрезаний), `font_floor` 0 нарушений.
- [x] `4C` 7/7 и `3C` 14/14 остаются зелёными; ассеты `3.265 MB`,
      `0` новых растровых байт.
- [x] Windows x64 VST3/Standalone, 0 MinGW DLL, 3 экспорта, system-deploy
      в `Program Files`, MD5 `cc4f159d9a8a43da7a982f5bdc52e366`.
- [x] Отчёт `docs/reports/iter_5C_report.md`, коллаж `visual_summary_collage.png`;
      коммит `2a41d0e`.
- [ ] Приёмка 5C в Ableton (шторка, ORDER, 14 пресетов).

## Итерация 6A — Воздух UI, tooltip-гигиена, Zero-Idle Hibernation

### 6A — Полировка + DSP CPU (закрыта, деплой отложен)
- [x] Top Bar перебалансирован: логотип `122 px`, `A > B` `54 px`,
      метр `98 px`, preset `180 px`, зазоры у разделителей `8–9 px`,
      `MIX/OUT` `12 px`, шевроны `< >` `~12 px`.
- [x] Двойной тултип убран: у ручек нет коротких `setTooltip`;
      `TooltipWindow` non-opaque, скруглённый LAF без чёрных углов.
- [x] Карточки: ручка Ø32, воздух `13 px` сверху, `11 px` до подписи и снизу;
      `GATE OFF` убран, gate-off `3.68:1`, linked-dim `5.17:1`.
- [x] `AdvInfoCard`: вертикальное центрирование, заголовок `12.5 px`,
      текст `11.8 px`, живые значения BPF/FB/ORDER/PURGE/CC.
- [x] Свитки: заголовок `+13 px` сверху, подзаголовок с зазором `4 px`,
      контент ниже; Scroll III «пилюли» с зазором `12 px`.
- [x] `fastTanh` Padé [7/6], max error `9.61e-5`, применён в Pre-Sat,
      Comb, Temporal feedback и SafetyLimiter.
- [x] Zero-Idle Hibernation: вход после `2.0 s` тишины, flush state,
      мгновенное пробуждение `0` сэмплов, speedup `3.97×`, wake diff `0.0`.
- [x] `validate_iter_6a.py`: **21/21 PASS**, включая `padding_air_audit`,
      143 ROI legibility, `125` multi-SR/block/mode fuzz, `53/53` dead-control.
- [x] 3C 14/14 и Dead-Control 53/53; пиксельные baseline 4C заменены
      air/legibility-гейтами 6A; ассеты `3.266 MB`, `0` новых растров.
- [x] Tab V: ячейки `SIGNAL ORDER` `36 px`, окно ноты `36 px`,
      drag вверх/вниз `12 px/полутон`, воздух до бейджа `MIDI` `6 px`.
- [x] Анимация `A>B` выровнена по слотам `22/10/22`, bbox `217…268`.
- [x] Windows x64 собран: 0 MinGW DLL, 3 экспорта, MD5
      `962a87e2f5f5cd2cca77cf9f51fa3593`.
- [x] Отчёт `docs/reports/iter_6A_report.md`, коллаж и метрики;
      коммиты `c0cece6`, `8da2031`, `5846da9`, `5dfd5dc`.
- [x] System-deploy финальной сборки `962a87e2…` выполнен, MD5 сверен,
      per-user дубля нет.
- [x] Приёмка 6A в Ableton Live перед 6B (NSIS/README).

## Итерация 6B — Релизная упаковка v1.0.0

### 6B — Release v1.0.0 (закрыта)
- [x] Версия `1.0.0`: `CMakeLists.txt` (`project` + `juce_add_plugin VERSION`),
      `AboutOverlay` (`v1.0.0`), `docs/MANIFEST.md` и `TODO.md`.
- [x] `dev/debug`-аудит: 0 `DBG(...)`, 0 dev-оверлеев, 0 временных логов в UI.
- [x] Windows Standalone получил нативную иконку рыцаря через `.rc` +
      `windres` (`.rsrc` присутствует в `.exe`).
- [x] Linux Release и Windows x64 Release собраны с `-O3 -fno-math-errno
      -ffp-contract=fast`, без `-mavx2`/`-march=native`.
- [x] `objdump`: 0 MinGW DLL, экспорты `GetPluginFactory`/`InitDll`/`ExitDll`,
      3/3; `strip --strip-unneeded` применён.
- [x] Регрессия v1.0.0: Null `0.0`, Silence `< -120 dBFS`, Phase `< 0.5 dB`,
      hibernation `>= 3×`, CPU RTF `< 0.025`, 14/14 пресетов, UTF-8, ассеты.
- [x] Три релизных скриншота `150 %` (`1440×1080`) в TrueColor WebP
      (`docs/images/ui_*.webp`), каждый `< 350 KB`; коллаж
      `docs/reports/iter_6B_plots/release_ui_showcase_collage.png`.
- [x] `README.md`: реальные UI-скриншоты, бейдж `v1.0.0 · released`,
      факты 53/14/Zero-Idle/0 MinGW DLL, 0 битых относительных ссылок,
      0 устаревших `TODO`/`Coming soon`.
- [x] `installer/glitch_knight_installer.nsi`: MUI2, x64/admin, полный VST3
      бандл в `Common Files\VST3`, Standalone + ярлык + `Uninstall.exe`,
      Add/Remove `DisplayVersion 1.0.0`, `Publisher Fedorov Audio`,
      `EstimatedSize`; без фиктивного PDF-мануала.
- [x] `src/scripts/build_release_artifacts.sh`: Setup.exe, Portable.zip,
      `SHA256SUMS.txt` (`sha256sum -c` PASS), `dist/` в `.gitignore`.
- [x] `src/scripts/validate_iter_6b.py`: релизные гейты + регрессия.
- [x] System-deploy `v1.0.0`, MD5 сверен, per-user дубля нет.
- [x] `CHANGELOG.md` `[1.0.0] - 2026-12-06`, отчёт
      `docs/reports/iter_6B_report.md`.
- [x] Финальный коммит `release(v1.0.0): ...` и тег `v1.0.0`.
- [x] Релиз `v1.0.0` закрыт.

## Итерация 7 — Релиз v1.1.0: 9 богемских миниатюр и новый брендинг

### 7 — Release v1.1.0 (закрыта)
- [x] `src/scripts/prepare_scroll_art.py`: 9/9 исходников по сигнатуре,
      композитинг на `#14110D`, квадратный кроп, `512×512` LANCZOS,
      edge-aware виньетка, JPEG `q=86`, JSON-отчёт.
- [x] `assets/scroll_*.jpg` (9 файлов), бюджет `assets/` поднят до `4.2 MB`
      (`4.182 MB`, 23 растра).
- [x] `GlitchKnightAssets` подключает все 9 миниатюр.
- [x] Брендинг v2: `*_v2.*` auto-select, MD5 источника в JSON;
      новый `.ico` 7 слоёв 32-bit, `brand_crest.png` `512×512` RGBA,
      `nsis_header.bmp` `150×57` 24-bit.
- [x] `AlchemicalScroll` переписан на кэш изображений: строго 1:1,
      `252×252` / `224×224`, двойная рамка и угловые скобки,
      кликабельные пилюли `I..V`, динамический подзаголовок Ордена.
- [x] Убрана 30-Гц перерисовка; repaint только на смену вкладки/`CORE_ORDER`.
- [x] Версия `1.1.0` в `CMakeLists.txt`, `AboutOverlay`, `README.md`.
- [x] Свежие `150%` скриншоты `1440×1080` WebP `< 350 KB`; README `17/17`.
- [x] `validate_iter_7.py`: 9/9 distinct, brand/NSIS audit, регрессия.
- [x] Linux + Windows Release, `.rc` с новым `.ico`, 0 MinGW DLL, 3 экспорта.
- [x] `dist/` артефакты `v1.1.0`, `sha256sum -c` PASS, system-deploy.
- [x] `CHANGELOG.md` `[1.1.0] - 2026-12-06`, отчёт `iter_7_report.md`,
      коммит и тег `v1.1.0`.

## Итерация 8 — Кинематический тумблер `INSTINCT`

### 8 — Toggle v2 (в работе)
- [x] `user/assets/sw_toggle_sheet.jpg` (2×2, 2048²) → 4 спрайта `256×256`:
      `sw_base.png`, `sw_lever_up.png`, `sw_lever_center.png`,
      `sw_lever_down.png` (border flood-fill + `binary_fill_holes`,
      1 px edge erode, `holes == 0`).
- [x] Единый масштаб рычагов `0.1549`, шарнир каждого в `(128,128)`,
      запас до краёв `12 px`; гайка `r_out = 78`.
- [x] `sw_lever_down` переосвещён сверху-слева (источник BR был инвертирован
      по вертикали): `+12 %` верх / `−12 %` низ, `top_lit_consistency`.
- [x] `ToggleSwitch3Way`: база + живая тень + кинематический рычаг,
      пружина 60 Гц (~110 мс соседняя / ~150 мс полная), 0 % CPU в покое.
- [x] `gk_ui_snapshot --toggle-strip`: 3 позиции + 5 фаз + 3× кропы + base-only.
- [x] `src/scripts/validate_toggle.py`: extraction/holes, pivots, motion,
      assets, UTF-8, Undo, DSP smoke, CPU; коллаж для Заказчика.
- [x] `docs/images/ui_front_panel.webp` пересобран (1440×1080 RGB, 338 KB).
- [x] Windows Release + system-deploy, `dist/` артефакты.
- [x] Отчёт `docs/reports/iter_toggle_report.md`, коммит `feat(ui)`.

### 8b — Hotfix `sw_base` (закрыта)
- [x] Первопричина: alpha кисти `black.withAlpha(0.24)` из Слоя 0
      наследовалась `Graphics::drawImage(sw_base)` (JUCE `renderImage`).
- [x] Каждый слой → `ScopedSaveState`, явные `setColour(white)` /
      `setOpacity(1.0)` перед базой и рычагом; тень ≤ `0.32`.
- [x] `SpriteMipCache::getSource()` + fallback, `get()` без пустого Image.
- [x] Гейты `base_luma_preservation` и
      `base_presence_first_frame_all_scales` (20/20).
- [x] Чистая Windows-сборка, system-deploy, `dist/`, отчёт
      `iter_toggle_fix_report.md`, коммит `fix(ui)`.

---

## Сквозной бэклог (кандидаты после MVP)
- [ ] A/B-морфинг состояния педали (интерполяция всех параметров).
- [ ] Пресеты с тегами и поиском.
- [ ] Дополнительные Drift Shape и Mutator-морфы по фидбеку Заказчика.
- [ ] Синтетический 4x12 IR + Amp-in-the-Loop proxy как постоянный CI-стенд.
- [ ] Опциональный стерео-spread только для клина/синтов (по умолчанию mono).

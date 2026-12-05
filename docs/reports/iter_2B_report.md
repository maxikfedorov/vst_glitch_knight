# ITERATION 2B REPORT — C++20 DSP Foundation, CLI-события и Windows VST3

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `2B` (боевая C++20 реализация DSP Foundation)
**Дата:** 2026-12-05
**Коммит реализации:** `04fb0fa8c43cb95d973b9909547af23ea70d507c`
(`feat(iter-2b): c++ dsp foundation, cli events and validated vst3`)
**Источники:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`,
`docs/reports/iter_2A_report.md`

---

## 1. Executive Summary

Stage 0, DI-Brain, Stage 1 (`SIEGE`) и Stage 3 (`PURGE` + Pick-Tap + Pre-Sat +
Safety Cage) перенесены из Python-прототипа в боевой C++20 (`src/dsp/`).
Добавлены `--event`, `--bpm` и телеметрия в `gk_cli`; процессор прокидывает BPM
из `AudioPlayHead` и MIDI. Windows VST3/Standalone пересобраны, проверены и
задеплоены в системную папку.

| Гейт | Статус | Результат |
| :--- | :---: | :--- |
| 1. Null Test (Bypass) | **PASS** | 10/10, `max|in−out| = 0.0`, stereo-изоляция |
| 2. Silence Sweep | **PASS** | 8/8, пик `−200.0 dBFS`, 0 NaN/Inf |
| 3. Clickless + SIEGE seams | **PASS** | все 4 drift-режима, seam/dry-max ≤ 0.82 |
| 4. Feedback Torture | **PASS** | ceiling `−0.1 dBFS`, 0 NaN/Inf, tail `−240 dB` |
| 5. DI-Brain causal | **PASS** | corr STRIKE `0.9978`, TAIL `0.9994`; TAIL в паузах `≤0.043` |
| 6. Pre-Sat aliasing | **PASS** | alias `1.69e-6` при 2x |
| 7. Dead-Control 34 | **PASS** | **34/34** (33 numeric + MIDI exception) |
| 8. Sweep Smoothness | **PASS** | max block-RMS jump `2.07 dB` |
| 9. Multi-SR × Block + RTF | **PASS** | 12/12, max RTF `0.0091` |
| Windows VST3/Standalone | **PASS** | 0 MinGW-DLL, 3 экспорта, MD5 совпал |
| Amp-in-the-Loop | **PASS** | 5 сценариев `wet + reamped` |

**Вывод:** DSP Foundation готов; Stage 2 можно проектировать в 3A поверх чистой
точки врезки в `GlitchKnightEngine`.

---

## 2. Архитектура C++ классов

### 2.1. Модули `src/dsp/`

| Класс | Файлы | Ответственность |
| :--- | :--- | :--- |
| `ParamSmoother` | `dsp_utils.h` | one-pole 15/40–70 ms, sample-accurate |
| `Biquad`, `DCBlocker`, `EnvFollower`, `RefFollower` | `dsp_utils.h` | RBJ-фильтры, DC, огибающие |
| `InputStage` | `input_stage.*` | DC 20 Hz, trim, gate 0.5 ms + hysteresis 6 dB |
| `DiBrain` | `di_brain.*` | BPF, fast/slow env, causal `E_ref`, STRIKE/TAIL/ENV |
| `TemporalCore` | `temporal_core.*` | ring 2.0 s, Lagrange-4, Hann, ZC, drift, duck, feedback |
| `AmpPrepStage` | `amp_prep_stage.*` | 2x Pre-Sat → PURGE EQ → Pick-Tap |
| `SafetyLimiter` | `safety_limiter.*` | knee 0.80, ceiling −0.1 dBFS, NaN/Inf flush |
| `GlitchKnightEngine` | `glitch_knight_engine.*` | маршрутизация, engage, mix/out, телеметрия |

Все аллокации — только в `prepare()`. В `processBlock` нет malloc/mutex/строк.
Буферы: `TemporalCore` ring `nextPow2(sr·2.0 + 16)` (1 MB float32 @192 kHz),
loop и feedback line — того же размера. Суммарно < 3 MB.

### 2.2. Маршрутизация и контракт Mono/Stereo

```text
Input (mono or stereo)
  └─ dry stereo ───────────────────────────────┐
  └─ (L+R)*0.5 → InputStage → DiBrain          │
        → TemporalCore (wet, dry при SIEGE off)│
        → AmpPrepStage (Pre-Sat→PURGE→PickTap) │
        → CORE_INSTINCT (1 / TAIL / STRIKE)    │
        → SYS_MIX → SYS_OUTPUT → crossfade ────┴─→ SafetyLimiter → Out
```

- `CORE_ENGAGE=false` и завершённый fade → **точный bypass** без лимитера.
- `CORE_ENGAGE` — линейный комплементарный кроссфейд **8 ms**.
- Wet всегда моно `(L+R)·0.5`, подаётся идентично в L/R; dry сохраняет стерео.

### 2.3. Ключевые формулы и исправления после 2A

1. **Pre-Sat Zero-Point Law (точное значение в нуле):**
   `y = tanh(G·(x + 0.25b) + b) − tanh(G·0.25b + b)`,
   `G = 1 + 8·drive`, `b = 0.35·drive·gate(env<-75 dBFS)`.
   Внутренний DC-blocker после шейпера.
2. **Порядок Stage 3:** `Pre-Sat → PURGE HPF/LPF/Mid → Pick-Tap`.
   Так PURGE гарантированно вычищает саб, рождённый асимметрией Pre-Sat.
3. **2x Pre-Sat:** фиксированный `juce::dsp::Oversampling`
   (`filterHalfBandPolyphaseIIR`); при `drive=0` блок полностью байпасится,
   в `[0…0.05]` — линейный кроссфейд dry ↔ 2x.
4. **Causal DI-Brain:** `E_ref` — attack 100 ms / release 3 s / clamp −55 dBFS.
   `slow_active` нормируется к `E_ref`, silence-gate −90 dB, TAIL
   `150/300 ms` + быстрый activity-gate `2/15 ms`.
5. **Кинетика `CORE_DECAY`:** при `d=0` дрейф выключен.
   - Tape-Stop: `v = 1 − 0.96·d·(1 − e^(−t/τ))`, `τ = 2.2 − 1.85d`.
   - Pitch-Up: `v = 1 + 1.0·d·(1 − e^(−t/τ))`.
   - Reverse: `v = −(1 − 0.90·d·(1 − e^(−t/τ)))` + обратный Hann-xfade.
   - Random-Chop: два read-head + Hann `2.5 ms`, амплитуда прыжков ∝ `d`.
6. **Loop feedback:** `w = loop + fb·tanh(LPF(DC(fbDelay(loopLen))))`,
   `fb ≤ 0.96`, честная задержка на длину петли.
7. **`ADV_ZC_SNAP` default = false** (обновлён APVTS и реестр).
8. Найден и исправлен баг прототипа: block-rate `ParamSmoother` читался через
   `current()` без `next()` — из-за этого Pre-Sat/PURGE/Decay не обновлялись.

### 2.4. CLI и телеметрия

`gk_cli` теперь поддерживает:
- `--event <sec>:<ID>=<VAL>` (повторяемый, сортировка, sample-accurate split);
- `--bpm <float>` (default 120);
- `--dump-telemetry <json>`: block-rate `strike`, `tail`, `envelope`, `siege`,
  `seam_jump`, `wraps`;
- в `--json-metrics`: `brain_*_max`, `siege_active_frac`, `input_clip`, RTF.

---

## 3. Инспекция и метрики (все 9 гейтов)

### 3.1. Null Test (Bypass)

10 файлов: 4 DI + delta + 110/440/7000 Гц + sweep + stereo-decorrelated.
`CORE_ENGAGE=0` → **`max|in−out| = 0.0`** во всех 10, `non_finite = 0`.
Stereo-проба сохраняет L/R изоляцию (CLI in-memory diff 0.0; файл после
24-bit re-encode даёт ≤1 LSB).

### 3.2. Silence Sweep

8 прогонов: 7 свипов (`Pre-Sat`, `PURGE`, `CLEAVE`, `DECAY`, `TEMPORAL_FB`,
`MIX`, `OUTPUT`) + переключение `ENGAGE/SIEGE` на тишине.
Пик выхода — **−200.0 dBFS**, 0 NaN/Inf, 0 кликов.

### 3.3. Clickless Switching & SIEGE Seam Audit

Seam metric = `seam_jump / max|dry[n]−dry[n−1]|` (block telemetry из C++).

| Режим | chug ratio | lead ratio |
| :--- | ---: | ---: |
| Tape-Stop | 0.022 | 0.194 |
| Pitch-Up | 0.042 | 0.186 |
| **Random-Chop** | **0.051** | **0.179** |
| Reverse | 0.511 | 0.820 |

Random-Chop: **64 → 0.051** (в 1250×) благодаря двухголовому Hann-crossfade.
Все режимы ниже естественного максимального наклона dry (< 1.0).

`CORE_DECAY` audit (Tape-Stop): `0 % / 65 % / 100 %` → seam jump
`0.00316 / 0.00213 / 0.00306`, RMS стабилен `−30.68…−30.73 dB`.

### 3.4. Feedback & Stability Torture

Импульс и chug при `FB=96 %`, `Pre-Sat=100 %`, `Input Trim=+12 dB`,
`Output=+12 dB`:

| Вход | Peak | Tail RMS | NaN/Inf | Ceiling |
| :--- | ---: | ---: | :---: | :---: |
| delta | **−0.100 dBFS** | −240 dB | 0 | PASS |
| chug (padded) | **−0.100 dBFS** | −240 dB | 0 | PASS |

Потолок `−0.1 dBFS` соблюдён; петля затухает после отпускания SIEGE.

### 3.5. DI-Brain (Causal C++)

| DI | STRIKE max | TAIL mean | TAIL max | TAIL в паузах ≥300 ms |
| :--- | ---: | ---: | ---: | ---: |
| chug | 0.989 | **0.248** | 0.704 | **0.000** |
| lead | 0.907 | **0.752** | 0.998 | **0.043** |
| clean | 0.999 | **0.799** | 1.000 | **0.000** |

Level-invariance (0 vs −12 dB): STRIKE corr **0.9978**, TAIL corr **0.9994**.
`CONSTANT / TAIL / STRIKE` дают разные уровни (chug: −35.72 / −42.83 / −43.02 dB;
lead: −34.05 / −36.50 / −46.39 dB).

### 3.6. Pre-Sat Aliasing (7 kHz)

| drive | alias ratio >8 kHz | peak |
| ---: | ---: | ---: |
| 0 % | 5.55e-14 | −5.16 dBFS |
| 100 % (2x) | **1.69e-6** | −0.41 dBFS |

Подавление на уровне 2x подтверждено; 4x не требуется.

### 3.7. Dead-Control Audit (34/34)

33 числовых + `ADV_BRAIN_MIDI` (requires MIDI note; документированное исключение).
Минимальные дельты (порог `> −100 dBFS`):

| Параметр | Δ RMS, dB | Статус |
| :--- | ---: | :---: |
| `ADV_BRAIN_BPF_HI` | −86.25 | PASS |
| `ADV_TEMPORAL_FB` | −84.68 | PASS |
| `ADV_BRAIN_BPF_LO` | −83.50 | PASS |
| `ADV_XFADE_MS` | −76.60 | PASS |
| `ADV_ZC_SNAP` | −75.09 | PASS |
| `ADV_LPF_MANUAL` | −74.80 | PASS |
| `ADV_MID_FREQ` | −75.42 | PASS |
| `CORE_CLEAVE` | −72.16 | PASS |
| `CORE_DECAY` | −72.55 | PASS |
| `ADV_DRIFT_CENTS` | −72.97 | PASS |
| `ADV_DRIFT_SHAPE` | −72.49 | PASS |
| `ADV_PRE_SAT_DRIVE` | −23.32 | PASS |
| `CORE_ENGAGE` | −33.57 | PASS |
| `SYS_OUTPUT` | −18.48 | PASS |
| `ADV_BRAIN_MIDI` | — | PASS (MIDI exception) |

Полная таблица 34 значений — в `validation_iter_2b.json`.

### 3.8. Sweep Smoothness

| Sweep | Max block-RMS jump | NaN | PASS |
| :--- | ---: | :---: | :---: |
| `CORE_CLEAVE 5→250` | 2.068 dB | 0 | ✅ |
| `CORE_DECAY 0→1` | 2.068 dB | 0 | ✅ |
| `CORE_PURGE 0→1` | 2.068 dB | 0 | ✅ |
| `SYS_MIX 0→100` | 1.150 dB | 0 | ✅ |
| `ADV_PRE_SAT_DRIVE 0→100` | 2.068 dB | 0 | ✅ |

Порог 8 dB; zipper/ступенек не обнаружено.

### 3.9. Multi-SR × Multi-Block + CPU RTF

12 комбинаций (44.1/48/96 kHz × 16/64/512/2048), random automation:

| SR | RTF min | RTF max |
| ---: | ---: | ---: |
| 44 100 | 0.00312 | 0.00362 |
| 48 000 | 0.00351 | 0.00400 |
| 96 000 | 0.00718 | **0.00906** |

Все < цели `0.05`; 0 NaN/Inf, 0 крэшей.

### 3.10. Windows VST3 / Standalone

| Артефакт | Размер | MinGW DLL | Экспорты |
| :--- | ---: | :---: | :--- |
| `Glitch Knight.vst3` | **10 079 705 B** (9.61 MiB) | нет | `GetPluginFactory`, `InitDll`, `ExitDll` |
| `Glitch Knight.exe` | **10 033 674 B** (9.57 MiB) | нет | — |

Зависимости — только системные Windows DLL. Деплой:
`C:\Program Files\Common Files\VST3\GlitchKnight.vst3`,
MD5 source/dest: **`1b5f68f6d39fbe15f0696ed5b0ed423a`** — совпал.

### 3.11. Amp-in-the-Loop рендеры

| Сценарий | Crest | Sub-Mud <120 | Centroid | Alias >8k |
| :--- | ---: | ---: | ---: | ---: |
| Raptio Tape-Stop (chug) | 17.58 dB | 4.03 % | 445 Hz | 7e-6 |
| IMD-Choking Drone (chug) | 16.71 dB | 3.38 % | 459 Hz | 7e-6 |
| PURGE 70 + Pick-Tap (lead) | 17.30 dB | 0.36 % | 1275 Hz | 8.1e-4 |
| TAIL (chug) | 17.65 dB | 5.21 % | 430 Hz | 1e-6 |
| STRIKE (clean) | 27.71 dB | 4.50 % | 389 Hz | 0 |

Файлы: `data/iter_2B/wet_*.wav` и `reamped_*.wav`.

### 3.12. Артефакты

| Артефакт | Путь |
| :--- | :--- |
| JSON валидации | `docs/reports/iter_2B_plots/validation_iter_2b.json` |
| Safety/Null | `docs/reports/iter_2B_plots/safety_and_null.png` |
| DI-Brain C++ | `docs/reports/iter_2B_plots/di_brain_cpp.png` |
| SIEGE clicks | `docs/reports/iter_2B_plots/siege_clicks.png` |
| Dead-Control | `docs/reports/iter_2B_plots/dead_control.png` |
| Reamp сценарии | `docs/reports/iter_2B_plots/reamp_scenarios.png` |
| Сводный коллаж | `docs/reports/iter_2B_plots/visual_summary_collage.png` |

---

## 4. Проблемы, Edge Cases и риски

1. **SIEGE на старте с нулевой историей.** Если `CORE_SIEGE=1` с первого сэмпла,
   петля захватывает нули. В реальной педали это « freeze пустоты»; тесты 2B
   включают SIEGE после прогрева истории (событием). В 4B UI стоит подсвечивать
   захват только после появления сигнала.
2. **2x Pre-Sat latency.** При `drive>0` wet-ветка получает задержку oversampler;
   dry/wet mix может дать фазовый сдвиг. При `drive=0` блок полностью байпасится.
   В 3B рассмотреть компенсацию задержки wet-ветки.
3. **`ADV_ZC_SNAP` default=false** по метрикам 2A/2B; в 2B реализован и доступен.
4. **Reverse seam ratio 0.82** — не клик, а сохранённый естественный наклон
   сигнала; относительно `dry max` < 1.0. Обратный Hann-xfade работает.
5. **Random-Chop** теперь бесшовный (0.051), но меняет питч на переходе
   (характер режима); в 3B это можно превратить в «grain pitch» фичу.
6. **Dead-Control MIDI.** `ADV_BRAIN_MIDI` нельзя проверить через CLI без
   MIDI-входа; помечен как документированное исключение, не «мёртвый».
7. **`E_ref` clamp −55 dBFS.** При экстремально тихом DI (< −55 dBFS) TAIL
   может завышаться; silence-gate и activity-gate это компенсируют на реальных DI.
8. **Gate на lead.** Шумовая полка `−51 dBFS` выше дефолтного порога `−60 dBFS`;
   gate не закрывается — ожидаемо, нужен ручной порог/адаптив в 4B.
9. **Amp-in-the-Loop** остаётся синтетическим стендом, не реальным усилителем;
   метрики пригодны для относительного сравнения.
10. **VST3 без `moduleinfo.json`** — тот же безопасный fallback до релиза 6.

---

## 5. Статус `TODO.md` и готовность к 3A

### Статус
- Итерация **2B закрыта**: все пункты чеклиста отмечены `[x]`.
- Windows VST3 пересобран, проверен и задеплоен в `Program Files`.
- `docs/PARAMETER_REGISTRY.md` обновлён: `ADV_ZC_SNAP = false`.
- Прототип 2A и боевой 2B совпадают по ключевым метрикам (STRIKE/TAIL, seam,
  alias, limiter), с исправленными багами (Zero-Point, causal E_ref, Random-Chop).

### Готовность к 3A (Stage 2 Harmonic Mutator)
- [x] Stage 0/Brain/SIEGE/PURGE стабильны и покрыты тестами.
- [x] Чистая точка врезки `TemporalCore → AmpPrepStage` для Stage 2.
- [x] 19 зарезервированных параметров прокинуты в `ParameterSnapshot`.
- [x] CLI умеет `--event/--bpm`, пригоден для автоматизации Mutator.
- [x] CPU RTF < 0.01, есть запас для 5 архетипов.

### Вопросы к Архитектору перед 3A
1. **Порядок Stage 2:** сразу все 5 архетипов в 3A или сначала SCREAM + CYBER,
   затем SHARD/FORGE/VEIL в 3B?
2. **SCREAM pitch shifter:** двухголовый delay `18–25 ms` с cosine-xfade —
   подтверждаем «шероховатый» характер без oversampling?
3. **CYBER:** квадратурный FreqShift через IIR-Гильберт или FIR-Гильберт
   (задержка/CPU)? RingMod до или после FreqShift?
4. **FORGE:** Karplus-Strong `T = 1/f_note`, E1–E4; MIDI-нота приоритетнее
   `CORE_DISCORD`?
5. **VEIL:** tape-comb с модуляцией или отдельный lo-fi тракт? Насколько
   агрессивно разрешать «выпадения памяти»?
6. **Portamento/stepped pitch:** `ADV_PITCH_SMOOTH` — 15 ms или 40 ms переход?
7. **Oversampling Stage 2:** только для Crush/Pre-Sat или для pitch-shifter тоже?

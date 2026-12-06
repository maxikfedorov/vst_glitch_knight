# ITERATION 3B REPORT — Stage 2 Harmonic Mutator в C++20, полный MIDI и Windows VST3

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `3B` (боевая C++20 реализация Stage 2, MIDI, 53/53 Dead-Control)
**Дата:** 2026-12-05
**Источники:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`,
`docs/reports/iter_2B_report.md`, `docs/reports/iter_3A_report.md`
**Валидатор:** `src/scripts/validate_iter_3b.py`
**JSON:** `docs/reports/iter_3B_plots/validation_iter_3b.json`

---

## 1. Executive Summary

Stage 2 полностью перенесён из Python-прототипа 3A в боевой C++20. Добавлены
`PitchShifter`, `HilbertFreqShifter`, `CombResonator`, `BitCrusher`,
`HarmonicMutator` (5 архетипов, 2 слота, per-mode trim), `StereoSpreader`,
два stateful-тракта `ADV_SIGNAL_ORDER`, полный MIDI-контур и MIDI-опции
`gk_cli`. Все 53 параметра APVTS проходят дифференциальный Dead-Control без
единого исключения.

| Гейт | Статус | Ключевой результат |
| :--- | :---: | :--- |
| 1. Null Test (Bypass) | **PASS** | 10/10, `max|in−out| = 0.0`, 0 NaN/Inf |
| 2. Silence Sweep / Zero-Point | **PASS** | 11/11, пик `−200.0 dBFS`, 0 NaN/Inf |
| 3. Primitives C++ | **PASS** | pitch `−12…+12 st`: `+26.4 / +5.7 / −5.0 / −12.8` цента; Hilbert `+32.8 dB`; Karplus E1–E4 `0.61 / 0.75 / 1.21 / 2.67` цента; VEIL duty `0 / 2.67 / 10.62 %` |
| 4. Switching / balance / order | **PASS** | click `1.000` (chug) / `0.343` (sine); баланс `±2.06 dB`; order diff `−11.97 dB` rel dry |
| 5. Stereo / mono | **PASS** | spread 0: `L−R = 0.0`; 100%: mono error `1.19e−7`, width `+3.12 dB` |
| 6. Feedback torture | **PASS** | peak `−0.10 dBFS` во всех 5 режимах; хвосты `≤ −99 dB`; 0 NaN/Inf |
| 7. Dead-Control | **PASS** | **53/53**, без исключений |
| 8. Multi-SR × Block + CPU | **PASS** | 60 комбинаций; max RTF `0.01906` @ 96 kHz (цель `< 0.025`) |
| 9. 6 Benchmark scenarios + reamp | **PASS** | 6/6, пик wet `−4.0…−11.1 dBFS`, reamp `−1.002 dBFS` |
| Windows VST3/Standalone | **PASS** | 9.64 MiB VST3 / 9.59 MiB EXE; 0 MinGW DLL; 3 экспорта; MD5 совпал |

**Вывод:** DSP-ядро 100% готово; UI-скелет не менялся. Следующая фаза — `4A`
(лицевая панель и базовый UX).

---

## 2. Архитектура C++ Stage 2

### 2.1. Новые модули `src/dsp/`

| Класс | Файлы | Ответственность |
| :--- | :--- | :--- |
| `PitchShifter` | `pitch_shifter.*` | two-head ring delay, Lagrange-4, raised-cosine xfade, окно `20–60 ms` со сглаживанием `60 ms`, ratio `28/5 ms`, micro cents, mix, wow/flutter |
| `HilbertFreqShifter` | `hilbert_freq_shifter.*` | 4+4 IIR allpass Гильберт, `I·cos + Q·sin` (верхняя полоса), RingMod/FreqShift morph, LFO несущей |
| `CombResonator` | `comb_resonator.*` | 6-point Lagrange fractional delay `1.5–29 ms`, damping LPF, DC `10 Hz`, `tanh`, feedback `≤ 0.985`, аналитическая калибровка Karplus |
| `BitCrusher` | `bit_crusher.*` | `4–16 bit`, `1–64×` дробный S/H + one-pole реконструкция, mix |
| `HarmonicMutator` | `harmonic_mutator.*` | 5 архетипов, 2 слота, `18 ms` warm-up + `20 ms` linear fade, per-mode trim, xorshift32, VEIL dropout scheduler |
| `StereoSpreader` | `stereo_spreader.*` | M/S с HP `200 Hz` на side, `L+R = 2M` точно, `L==R` при `0 %` |
| `GlitchKnightEngine` | `glitch_knight_engine.*` | два stateful-тракта порядка, MIDI, `CORE_INSTINCT` depth, mono/stereo контракт |

### 2.2. Тракт и два порядка

```text
Input -> Stage 0 -> DI-Brain
  Path A: Temporal -> Mutator -> AmpPrep -> StereoSpread -> Mix/Out -> Safety
  Path B: Mutator -> Temporal -> AmpPrep -> StereoSpread -> Mix/Out -> Safety
```

- Активный тракт обрабатывается всегда; неактивный **спит** (`idle-sleep`).
- При смене `ADV_SIGNAL_ORDER`: неактивный тракт сбрасывается, прогревается
  живым сигналом `18 ms`, затем линейный комплементарный кроссфейд `20 ms`.
- `CORE_INSTINCT` (`CONSTANT/TAIL/STRIKE`) — one-pole `15 ms` — модулирует
  **только глубину HarmonicMutator**; захваченный буфер `SIEGE` не глушится.
- `CORE_ENGAGE` — прежний линейный `8 ms` fade; при завершённом fade bypass
  побитово точный.

### 2.3. Питч-шифтер

- Две головы на `W/2`, 4-точечный Лагранж, raised-cosine кроссфейд.
- `W = clip(20 + 4·|semitones|, 20, 60) ms`, сглаживание самой `W` — `60 ms`.
- Ratio: `ADV_PITCH_SMOOTH = true` — `28 ms`, `false` — `5 ms`.
- `ADV_PITCH_MICRO` (`±50 cents`) складывается с интервалом.
- `ADV_PITCH_MIX` — линейный бленд dry/pitched.
- VEIL использует ratio-модуляцию wow/flutter (две синусоиды).

### 2.4. Гильберт, Comb/Karplus, Crusher

- IIR-Гильберт 4+4, коэффициенты Bernsee; измеренное подавление `+32.8 dB`
  на 440 Гц (верхняя полоса `635 Hz`, образ `245 Hz`). Выше `3 kHz`
  аппроксимация деградирует; `PURGE LPF` в Stage 3 снимает образ.
- `CombResonator`: 6-точечный Лагранж (улучшил E4 с `11.0` до `2.67` цента),
  демпфирующий LPF, DC `10 Hz`, `tanh`, feedback `≤ 0.985`. Калибровка
  Karplus вычитает **только** фазовую задержку damping LPF; DC-blocker
  остаётся частью петли (как доказано в 3A).
- `BitCrusher`: в CYBER `ADV_BIT_DEPTH`/`ADV_SR_REDUCE` подключены напрямую;
  в SHARD/VEIL они работают как «усилители» внутреннего краша
  (`bits = min(param, internal)`, `red = max(param, internal)`), поэтому
  характер архетипов сохраняется, а контролы не мертвы.

### 2.5. Пять архетипов и статический trim

| Режим | Ключевые элементы | Trim |
| :--- | :--- | ---: |
| `I. SCREAM` | pitch по `DISCORD`, comb + LFO slapback, `WRATH` mix | `1.30` |
| `II. CYBER` | Ring/FreqShift morph, LFO несущей, crush | `1.20` |
| `III. SHARD` | random packet delay `1.5–25 ms`, 2 ms smoothing, resonant comb, crush | `1.10` |
| `IV. FORGE` | Karplus `E1–E4` / MIDI note, damping/detune | `2.15` |
| `V. VEIL` | detune `±50 c`, wow/flutter, lo-fi, dropouts | `0.51` |

Trim подобран статически (без auto-RMS, чтобы не портить динамику палм-мьютов)
по эталонным DI. Баланс при `WRATH = 50 %`: см. §3.4.

### 2.6. MIDI-контур

`GlitchKnightEngine` обрабатывает `juce::MidiBuffer` **sample-accurately**
(сегменты между событиями), без аллокаций (фиксированный массив 256 событий).

- `SYS_MIDI_CHANNEL`: `Omni` или `1..16`.
- `ADV_MIDI_NOTE_MIN/MAX`: фильтр диапазона.
- `ADV_MIDI_PITCH_FOLLOW`: Note-On переопределяет `CORE_DISCORD`, note
  **защёлкивается** после Note-Off; до первой ноты используется `CORE_DISCORD`.
- `ADV_PITCHBEND_RANGE`: живой pitch bend (`0..16383`, центр `8192`).
- `ADV_BRAIN_MIDI`: Note-On дополнительно триггерит `STRIKE`/`TAIL` в `DiBrain`.
- FORGE использует MIDI-ноту напрямую; CYBER/SCREAM/SHARD/VEIL — нормализованный
  note override `(note−min)/(max−min)` вместо `CORE_DISCORD`.
- `gk_cli`: `--midi-note <sec>:<note>:<vel>:<dur>[:<ch>]`, `--midi-cc`,
  `--pitchbend`; JSON содержит `active_mode`, `midi_note`, `midi_have_note`,
  `pitchbend_semis`, `veil_dropout_frac`.

### 2.7. Память и CPU

- Все буферы — в `prepare()`; `processBlock` без `malloc`, `mutex`, строк.
- Оценка: два `TemporalCore` (по 3×2 s ring) + два `HarmonicMutator`
  (pitch ring, comb ring, temp buffers) ≈ **6.5 MB** @ 96 kHz. Это осознанная
  плата за два stateful-тракта `ADV_SIGNAL_ORDER` (решение Архитектора 7).
- CPU: max RTF `0.01906` @ 96 kHz; steady-state `0.01477`, transition
  (переключения режимов/порядка) `0.01383`. Цель `< 0.025` выполнена.

---

## 3. Инспекция и метрики

### 3.1. Null Test (Bypass)

10 файлов: 4 DI + delta + 110/440/7000 Гц + sweep + stereo-decorrelated.
`CORE_ENGAGE=0` → **`max|in−out| = 0.0`** во всех, `non_finite = 0`.

### 3.2. Silence / Zero-Point

11 прогонов: свипы `CORE_WRATH`, `CORE_DISCORD`, `CORE_DECAY`, `CORE_PURGE`,
`ADV_COMB_FEEDBACK`, `ADV_BIT_DEPTH`, `ADV_SR_REDUCE`, `ADV_STEREO_SPREAD`,
`ADV_SIGNAL_ORDER`, `CORE_ORDER` и event-тоглы `ENGAGE/SIEGE/ORDER`.
Пик выхода — **`−200.0 dBFS`**, 0 NaN/Inf.

### 3.3. Примитивы C++

**Pitch (sine 440 Hz):**

| Интервал | Цель, Hz | Измерено, Hz | Ошибка, центы | Slope ratio |
| ---: | ---: | ---: | ---: | ---: |
| −12 | 220.000 | 223.380 | **+26.42** | 1.000 |
| −1 | 415.305 | 416.690 | **+5.74** | 1.000 |
| +1 | 466.164 | 464.810 | **−5.04** | 1.011 |
| +12 | 880.000 | 873.520 | **−12.79** | 1.000 |

Lead DI: dry peak `1762.09 Hz`; ratio error `−0.25 / +0.04 / −0.00 / +0.14 %`.
Свип `CORE_DISCORD 0→1`: RMS jump `9.13 dB` (легитимный подъём уровня при
pitch-up), **slope ratio `2.349`** — щелчков нет (порог `< 3.0`).

**Hilbert:** wanted `635.0 Hz`, image `245.0 Hz`, подавление **`32.8 dB`**
(порог `≥ 30 dB`).

**Karplus (импульс, ringdown после 0.5 s):**

| Нота | Цель, Hz | Измерено, Hz | Ошибка, центы |
| :--- | ---: | ---: | ---: |
| E1 | 41.203 | 41.218 | **0.61** |
| E2 | 82.407 | 82.443 | **0.75** |
| E3 | 164.814 | 164.929 | **1.21** |
| E4 | 329.628 | 330.137 | **2.67** |

FORGE на скребках: MIDI note `40` (E2) → prominence `33.3 dB`;
`DISCORD = 2/3` (E3) → `31.7 dB`. MIDI-нота защёлкнута
(`midi_note = 40`, `midi_have_note = true`).

**VEIL dropout telemetry:**

| `CORE_DECAY` | dropout fraction |
| ---: | ---: |
| 0.0 | **0.0000** |
| 0.5 | **0.0267** (2.67 %) |
| 1.0 | **0.1062** (10.62 %) |

### 3.4. Switching, баланс, signal order

**Баланс 5 режимов @ `WRATH = 50 %` (эталонные DI):**

| Режим | RMS, dBFS |
| :--- | ---: |
| SCREAM | −31.40 |
| CYBER | −31.67 |
| SHARD | −31.32 |
| FORGE | −30.13 |
| VEIL | −28.56 |

Максимальное отклонение от среднего — **`2.06 dB`** (гейт `±2.5 dB`);
полный размах `3.11 dB`. Auto-RMS не используется.

**Переключение режимов (`CORE_ORDER`):**

| Сигнал | Click ratio | Max fade bump |
| :--- | ---: | ---: |
| Drop-E chug | **1.000** | `−28.5 dB` |
| Sine 440 | **0.343** | `0.0 dB` |

**`ADV_SIGNAL_ORDER`** (Tape-Stop SIEGE, `WRATH=100`, `DECAY=100`):
разница порядков **`−11.97 dB`** относительно dry; crossfade click ratio
**`0.964`**; 0 NaN/Inf.

### 3.5. Stereo / mono

| Метрика | Значение |
| :--- | ---: |
| spread 0: `max|L−R|` (wet, после engage) | **0.0** |
| spread 100: `max|(L+R)/2 − M|` | **1.19e−7** |
| width @ 100 % | **+3.12 dB** |
| non-finite | 0 |

Тест изолирует wet-ветку через `SYS_MIX = 100`; иначе сухой стерео-путь
сам по себе даёт ненулевой `L−R`.

### 3.6. Feedback / Stability Torture

`ADV_COMB_FEEDBACK=98.5`, `ADV_TEMPORAL_FB=96`, `WRATH=100`,
`PRE_SAT=100`, `INPUT_TRIM=+12`, `OUTPUT=+12`, `SIEGE` random-chop:

| Режим | Peak | Tail RMS (последние 0.5 s) | NaN/Inf |
| :--- | ---: | ---: | :---: |
| SCREAM | **−0.10 dBFS** | −99.22 dB | 0 |
| CYBER | **−0.10 dBFS** | −120.00 dB | 0 |
| SHARD | **−0.10 dBFS** | −120.00 dB | 0 |
| FORGE | **−0.10 dBFS** | −119.53 dB | 0 |
| VEIL | **−0.10 dBFS** | −120.00 dB | 0 |

Потолок `−0.1 dBFS` соблюдён; петли затухают.

### 3.7. Dead-Control Audit — 53/53

Все 53 параметра APVTS: 9 CORE, 3 SYS, 10 ADV I, 9 ADV II, 10 ADV III,
7 ADV IV, 5 ADV V. MIDI-параметры проверены через `--midi-note`,
`--pitchbend`, `--midi-cc`; `ADV_BRAIN_MIDI` — через Note-On.
Исключений нет.

Минимальные дельты (порог `> −100 dB`):

| Параметр | Δ RMS, dB |
| :--- | ---: |
| `ADV_BRAIN_BPF_HI` | −91.43 |
| `ADV_BRAIN_BPF_LO` | −88.70 |
| `ADV_MID_FREQ` | −78.21 |
| `ADV_LPF_MANUAL` | −77.59 |
| `ADV_ZC_SNAP` | −72.47 |
| `ADV_MID_GAIN` | −69.79 |
| `ADV_PICK_BLEND` | −66.48 |
| `ADV_TEMPORAL_FB` | −64.18 |

`ADV_CRUSH_MIX` проверяется в релевантном контексте (`BIT_DEPTH=4`,
`SR_REDUCE=16`), потому что 16-bit/1× crusher намеренно прозрачен.

### 3.8. Multi-SR × Multi-Block + CPU

60 комбинаций: 3 SR × 4 блока × 5 режимов, random automation
(`SIEGE`, `DECAY`, `DISCORD`).

| SR | RTF min | RTF max |
| ---: | ---: | ---: |
| 44 100 | 0.00465 | 0.00933 |
| 48 000 | 0.00528 | 0.00961 |
| 96 000 | 0.01021 | **0.01906** |

Steady-state 96 kHz: `0.01477`; transition (частые смены режима/порядка):
`0.01383`. Все `< 0.025`; 0 NaN/Inf.

### 3.9. Amp-in-the-Loop: 6 Benchmark Scenarios

| Сценарий | Wet peak | Wet RMS | Reamp crest | Sub<120 | Alias>8k | Centroid |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 Northlane SCREAM +24 | −10.27 | −31.71 | 15.86 | 5.59 % | 6.3e−5 | 1166 Hz |
| 02 Mirar CYBER chug | −6.72 | −31.77 | 16.17 | 2.47 % | 6e−6 | 694 Hz |
| 03 Raptio kinetic breakdown | −9.59 | −32.17 | 18.88 | 1.34 % | 1e−6 | 397 Hz |
| 04 IMD-choking drone | −9.82 | −34.15 | 17.05 | 1.51 % | 5e−6 | 513 Hz |
| 05 FORGE tuned scrapes MIDI | −4.03 | −23.45 | 17.20 | 7.19 % | 7e−6 | 537 Hz |
| 06 VEIL corrupted clean | −11.09 | −26.65 | 17.03 | 1.29 % | 0 | 477 Hz |

Reamped peak — `−1.002 dBFS` (калибровка proxy; у VEIL `−1.013`).
Файлы: `data/iter_3B/wet_*.wav`, `data/iter_3B/reamped_*.wav` (gitignored,
воспроизводятся валидатором).

### 3.10. Windows VST3 / Standalone

| Артефакт | Размер | MinGW DLL | Экспорты |
| :--- | ---: | :---: | :--- |
| `Glitch Knight.vst3` | `10 107 353 B` (9.64 MiB) | нет | `GetPluginFactory`, `InitDll`, `ExitDll` |
| `Glitch Knight.exe` | `10 059 786 B` (9.59 MiB) | нет | — |

Деплой: `C:\Program Files\Common Files\VST3\GlitchKnight.vst3`; MD5 source/dest: `8296d2a7523f393fae13927a87ad30fb`.
Per-user дубля нет; в системе один актуальный бандл. Ableton был закрыт. `moduleinfo.json` — безопасный fallback при кросс-компиляции.

### 3.11. Артефакты

| Артефакт | Путь |
| :--- | :--- |
| Валидатор | `src/scripts/validate_iter_3b.py` |
| JSON | `docs/reports/iter_3B_plots/validation_iter_3b.json` |
| Примитивы | `docs/reports/iter_3B_plots/primitives_3b.png` |
| Switching / balance | `docs/reports/iter_3B_plots/switching_3b.png` |
| Dead-Control | `docs/reports/iter_3B_plots/dead_control_3b.png` |
| 6 сценариев | `docs/reports/iter_3B_plots/aip_6_scenarios.png` |
| Сводный коллаж | `docs/reports/iter_3B_plots/visual_summary_collage.png` |
| Аудио | `data/iter_3B/` (gitignored) |

---

## 4. Проблемы, аномалии и Edge Cases

1. **Баланс `±2.06 dB`** при цели `±2 dB` (архитектурное решение 6) и гейте
   `±2.5 dB`. Статические trim-константы подобраны по эталонным DI; VEIL
   остаётся самым громким. Дальнейшая подстройка — вопрос 4A (общий Output/Mix).
2. **Pitch sweep `CORE_DISCORD 0→1`** даёт RMS jump `9.13 dB`, но slope ratio
   `2.349`: это не щелчок, а рост уровня при pitch-up до `+12 st` (r=2.0).
   Гейт оценивает именно slope, а RMS вынесен в отчёт.
3. **E4 Karplus:** 4-точечный Лагранж давал `11.0` цента; 6-точечный в
   `CombResonator` снизил до `2.67`. Pitch shifter по-прежнему 4-точечный
   (требование ТЗ), но его ошибка на октавах `26/−13` центов.
4. **FORGE на скребках:** пик E2 подтянут широкополосным входом; собственная
   настройка петли доказана импульсом (`0.75` цента E2). Для точной тональности
   MIDI-нота имеет приоритет над `CORE_DISCORD`.
5. **Hilbert выше 3 kHz** деградирует; `PURGE LPF` в Stage 3 снимает образ.
   FIR не внедрялся (решение 3A: оставить IIR 4+4).
6. **`ADV_SIGNAL_ORDER`:** разница порядков зависит от SIEGE. При выключенном
   SIEGE Temporal — pass-through, и порядки могут совпадать; тест использует
   Tape-Stop SIEGE. В steady-state неактивный тракт спит, но занимает память
   (~2× Temporal).
7. **Stereo-инвариант `L==R`** относится к wet-ветке. Финальный выход содержит
   сухой стерео-путь; тест изолирует wet через `SYS_MIX=100`. Первые `8 ms`
   ENGAGE fade также смешивают dry.
8. **MIDI latch:** Note-Off не сбрасывает ноту при `ADV_MIDI_PITCH_FOLLOW`;
   следующая принятая нота заменяет её. Вне диапазона/канала ноты игнорируются,
   предыдущая остаётся.
9. **`--midi-cc`** парсится и передаётся в engine, но CC-learn/маппинг —
   задача `5A`; в 3B CC не привязан к параметрам.
10. **`ADV_CRUSH_MIX`** при 16-bit/1× прозрачен по определению; Dead-Control
    использует `BIT_DEPTH=4`, `SR_REDUCE=16`, иначе контрол «мёртв» только
    в нерелевантном контексте.
11. **Memory ~6.5 MB** вместо `< 4 MB` из плана 3A: два stateful-тракта
    порядка. Архитектор одобрил `2×` памяти ради бесшовного
    `ADV_SIGNAL_ORDER`.
12. **Windows `moduleinfo.json`** не генерируется при кросс-компиляции
    (`VST3_AUTO_MANIFEST FALSE`) — прежний безопасный fallback.

---

## 5. Статус `TODO.md` и готовность к 4A

### Статус
- Итерация **3B закрыта**: все пункты чеклиста `[x]`.
- DSP-ядро 100%: 5 архетипов, оба порядка, stereo, полный MIDI.
- Все 53 параметра APVTS живые; Dead-Control 53/53.
- Windows VST3/Standalone собраны, проверены и задеплоены.
- UI не менялся (скелет).

### Готовность к 4A
- [x] `HarmonicMutator` и 19 оживающих параметров.
- [x] Clickless `CORE_ORDER` и `ADV_SIGNAL_ORDER`.
- [x] `CORE_INSTINCT` не глушит SIEGE.
- [x] MIDI note latch / bend / channel / range.
- [x] CPU `0.0191` @ 96 kHz, запас до `0.025`.
- [x] 6 эталонных сценариев для прослушивания.

### Вопросы к Архитектору перед 4A
1. **Баланс:** оставить `±2.06 dB` или поджать VEIL/SCREAM до строгих `±2 dB`
   статическими trim?
2. **Windows deploy path:** оставить системный
   `C:\Program Files\Common Files\VST3\GlitchKnight.vst3` (Ableton 11 видел
   именно его) или перейти на per-user? В отчёте зафиксирован фактический путь.
3. **`--midi-cc`:** подтверждаем, что CC-learn/маппинг уходит в `5A`, а в 3B
   CC только транспортируется?
4. **VEIL dropouts:** 2.67 % при `DECAY=50` и 10.62 % при `100` — принимаем,
   или усилить до верхней границы 4 % / 15 %?
5. **SHARD/VEIL crush:** `ADV_BIT_DEPTH`/`ADV_SR_REDUCE` работают как
   усилители внутреннего краша; оставляем так или делаем прямыми контролями?
6. **`ADV_SIGNAL_ORDER`:** подтверждаем `2×` памяти Temporal/Mutator ради
   idle-sleep и бесшовности?
7. **UI 4A:** какие 7 CORE-контролов и 2 футсвича рисуем первыми, и нужен ли
   сразу `Alchemical Signal Scroll` или позже в 5A?

### Следующий шаг
`4A`: лицевая панель Hammond 1590XX, 7 CORE-контролов, 2 футсвича, LED,
Global Mix/Output, фиксация окна и `SpriteMipCache`; Advanced-шторка — в 5A.

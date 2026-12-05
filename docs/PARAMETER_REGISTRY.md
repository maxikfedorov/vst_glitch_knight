# PARAMETER REGISTRY — Glitch Knight (final for Iteration 1B)

Итоговый очищенный реестр APVTS. Заменяет `docs/PARAMETER_REGISTRY_DRAFT.md`
(черновик помечен устаревшим). ID стабильны: UI может скрывать параметр,
но ID остаётся в APVTS для совместимости DAW-проектов и пресетов.

Обозначения: `F` — `AudioParameterFloat`, `C` — `AudioParameterChoice`,
`B` — `AudioParameterBool`. Skew — форма отклика ручки.

## CORE — лицевая панель

| ID | Тип | Диапазон / позиции | Default | Skew | Назначение |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `CORE_WRATH` | F | 0.0 … 1.0 | 0.50 | `x^1.8` | Глубина/агрессия активного Mutator-режима |
| `CORE_DISCORD` | F | 0.0 … 1.0 (контекстно) | 0.50 | linear | Мастер частоты/интервала активного режима |
| `CORE_CLEAVE` | F | 5 … 250 ms | 60 ms | log | Длина петли SIEGE (или BPM-доля) |
| `CORE_DECAY` | F | 0.0 … 1.0 | 0.40 | exp | Скорость деградации / модуляция / хаос |
| `CORE_PURGE` | F | 0.0 … 1.0 | 0.30 | linear-param | Pre-Amp гигиена (HPF/LPF/2.2 kHz/атака) |
| `CORE_INSTINCT` | C | `CONSTANT`, `TAIL`, `STRIKE` | `CONSTANT` (0) | — | Триггер DI-Brain |
| `CORE_ORDER` | C | `I.SCREAM`, `II.CYBER`, `III.SHARD`, `IV.FORGE`, `V.VEIL` | `I.SCREAM` (0) | — | Архетип Mutator |
| `CORE_ENGAGE` | B | false / true | true | — | Главный активный bypass (Latch) |
| `CORE_SIEGE` | B | false / true | false | — | Momentary/Latch захват буфера |

## SYS — глобальные автоматизируемые параметры

| ID | Тип | Диапазон / позиции | Default | Назначение |
| :--- | :--- | :--- | :--- | :--- |
| `SYS_MIX` | F | 0 … 100 % | 100 % | Глобальный Mix |
| `SYS_OUTPUT` | F | −18 … +12 dB | 0 dB | Глобальный Output |
| `SYS_MIDI_CHANNEL` | C | `Omni`, `1` … `16` | `Omni` (0) | Единственный MIDI-канал |

`SYS_MIX_LOCK` **не входит в APVTS** и не автоматизируется: хранится отдельным
булевым свойством в состоянии плагина (`ValueTree`, вне дерева APVTS), поэтому
загрузка пресета его не затирает.

Не входят в APVTS (неавтоматизируемое UI-состояние / `PropertiesFile`):
масштаб UI (`85/100/115/130/150 %`), tooltips/help, сброс настроек (UI-экшен).

## ADV I — INPUT & BRAIN

| ID | Тип | Диапазон / позиции | Default | Назначение |
| :--- | :--- | :--- | :--- | :--- |
| `ADV_INPUT_TRIM` | F | −12 … +12 dB | 0 dB | Входной трим |
| `ADV_GATE_ENABLE` | B | false / true | false | Быстрый Input Gate |
| `ADV_GATE_THRESHOLD` | F | −80 … −20 dBFS | −60 dBFS | Порог гейта |
| `ADV_GATE_RELEASE` | F | 5 … 500 ms | 80 ms | Release гейта |
| `ADV_BRAIN_SENS` | F | 0 … 100 % | 50 % | Чувствительность DI-Brain |
| `ADV_BRAIN_ATTACK` | F | 1 … 50 ms | 5 ms | Окно Fast-детектора |
| `ADV_BRAIN_RELEASE` | F | 20 … 500 ms | 100 ms | Окно Slow-детектора |
| `ADV_BRAIN_BPF_LO` | F | 80 … 400 Hz | 150 Hz | Нижняя граница BPF анализа |
| `ADV_BRAIN_BPF_HI` | F | 2000 … 8000 Hz | 4000 Hz | Верхняя граница BPF анализа |
| `ADV_BRAIN_MIDI` | B | false / true | false | MIDI-модуляция Brain |

## ADV II — TEMPORAL (SIEGE)

| ID | Тип | Диапазон / позиции | Default | Назначение |
| :--- | :--- | :--- | :--- | :--- |
| `ADV_SIEGE_LATCH` | B | false / true | false | Momentary vs Latch для SIEGE |
| `ADV_BPM_SYNC` | B | false / true | false | Синхронизация CLEAVE к BPM |
| `ADV_CLEAVE_DIV` | C | `1/64`, `1/32`, `1/32T`, `1/16`, `1/16T`, `1/8`, `1/4` | `1/16` (3) | BPM-доля петли |
| `ADV_XFADE_MS` | F | 1 … 8 ms | 3 ms | Микро-кроссфейд границ петли |
| `ADV_ZC_SNAP` | B | false / true | **false** | Zero-Crossing Snap |
| `ADV_DRIFT_SHAPE` | C | `Tape-Stop`, `Pitch-Up`, `Random-Chop`, `Reverse` | `Tape-Stop` | Кинетика дрейфа |
| `ADV_THRU_DUCK` | F | 0 … 100 % | 50 % | Баланс live-thru / duck |
| `ADV_TEMPORAL_FB` | F | 0 … 96 % | 0 % | Feedback петли (cap < 1.0) |
| `ADV_DRIFT_CENTS` | F | −50 … +50 cents | 0 cents | Микродетюн/дрейф петли |

## ADV III — MUTATOR (без дублей `CORE_DISCORD`)

`CORE_DISCORD` — единственный мастер интервала/частоты. В этой вкладке только
ортогональные параметры.

| ID | Тип | Диапазон / позиции | Default | Назначение |
| :--- | :--- | :--- | :--- | :--- |
| `ADV_PITCH_MIX` | F | 0 … 100 % | 100 % | Баланс питч-головы |
| `ADV_PITCH_SMOOTH` | B | false (stepped) / true (smooth) | true | Stepped vs Smooth |
| `ADV_PITCH_MICRO` | F | −50 … +50 cents | 0 cents | Тонкий сдвиг поверх интервала |
| `ADV_COMB_DELAY` | F | 1.5 … 25 ms | 8 ms | Длина слэпбэк-комба |
| `ADV_COMB_FEEDBACK` | F | 0 … 98.5 % | 40 % | Feedback комба |
| `ADV_RING_FS_MORPH` | F | 0 … 100 % | 50 % | RingMod ↔ FreqShift морф |
| `ADV_BIT_DEPTH` | F | 4 … 16 bit | 16 bit | Bit reduction |
| `ADV_SR_REDUCE` | F | 1 … 64× | 1× | Sample-rate reduction |
| `ADV_CRUSH_MIX` | F | 0 … 100 % | 0 % | Баланс Crush-ветки |
| `ADV_MIDI_PITCH_FOLLOW` | B | false / true | false | MIDI-трекинг питча/FORGE-ноты |

## ADV IV — AMP-PREP (PURGE)

| ID | Тип | Диапазон / позиции | Default | Назначение |
| :--- | :--- | :--- | :--- | :--- |
| `ADV_HPF_MANUAL` | F | 20 … 400 Hz | 30 Hz | Ручной HPF |
| `ADV_LPF_MANUAL` | F | 3000 … 20000 Hz | 20000 Hz | Ручной LPF |
| `ADV_MID_FREQ` | F | 800 … 5000 Hz | 2200 Hz | Частота Mid-Focus Bell |
| `ADV_MID_GAIN` | F | 0 … +6 dB | 0 dB | Усиление Mid-Focus |
| `ADV_PICK_BLEND` | F | 0 … 100 % | 50 % | Возврат Transient Pick-Tap |
| `ADV_PRE_SAT_DRIVE` | F | 0 … 100 % | 0 % | Pre-Saturation Drive |
| `ADV_PURGE_LINK` | B | false / true | true | PURGE-макрос управляет HPF/LPF |

## ADV V — ROUTING & MIDI

| ID | Тип | Диапазон / позиции | Default | Назначение |
| :--- | :--- | :--- | :--- | :--- |
| `ADV_SIGNAL_ORDER` | C | `Temporal→Mutator`, `Mutator→Temporal` | `Temporal→Mutator` | Порядок стадий 1/2 |
| `ADV_STEREO_SPREAD` | F | 0 … 100 % | 0 % | Стерео-распространение (0 = mono) |
| `ADV_MIDI_NOTE_MIN` | C | 0 … 127 | 24 | Нижняя нота диапазона |
| `ADV_MIDI_NOTE_MAX` | C | 0 … 127 | 96 | Верхняя нота диапазона |
| `ADV_PITCHBEND_RANGE` | F | 1 … 24 st | 12 st | Диапазон pitch-bend |

## Контекстный маппинг `CORE_DISCORD` (0…1)

| Режим | 0.0 | 0.17 | 0.33 | 0.5 | 0.67 | 0.83 | 1.0 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| I. SCREAM | −12 st | −1 st | 0 st | +1 st | +6 st | +11 st | +12 st |
| II. CYBER | Ring 20 Hz / FS −1000 | Ring 110 / −500 | Ring 300 / −100 | Ring 700 / 0 | Ring 1200 / +250 | Ring 2500 / +600 | Ring 5000 / +1000 |
| III. SHARD | Comb 1.5 ms | Comb 3 ms | Comb 5 ms | Comb 8 ms | Comb 12 ms | Comb 18 ms | Comb 25 ms |
| IV. FORGE | E1 | E1+ | E2 | E2+ | E3 | E3+ | E4 |
| V. VEIL | −50 c | −25 c | −8 c | 0 c | +8 c | +25 c | +50 c |

`IV.FORGE` покрывает **E1…E4** (3 октавы от Drop E). Точная MIDI-нота
`E1 = 28`, `E4 = 64`; маппинг `CORE_DISCORD` в ноту — равномерный по полутонам.

## Инварианты

1. `ParameterSnapshot` — плоский POD, заполняется один раз на блок; без аллокаций/блокировок.
2. Сглаживание: уровни ~15 ms, частоты/время ~40–70 ms по сэмплам.
3. Choice-параметры не удалять; переименование позиции сохраняет индекс.
4. Смена `CORE_ORDER` — прогрев слота + линейный комплементарный кроссфейд 15–20 ms.
5. Mix/Output — вне петель; лимитер строго после Output.

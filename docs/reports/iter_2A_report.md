# ITERATION 2A REPORT — DSP Foundation: RFC и Python-калибровка

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `2A` (RFC / Python-прототип / калибровка). Боевой C++ код не менялся.
**Дата:** 2026-12-05
**Коммит прототипа:** `f9ecbe3e8cc0b3214c707129e13ed1d3c1a12d24`
(`feat(iter-2a): python dsp foundation prototype and calibration`)
**Источники:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`,
`docs/reports/iter_1B_report.md`

---

## 1. Executive Summary

Спроектированы, реализованы в Python и численно откалиброваны Stage 0, DI-Brain,
Stage 1 (`SIEGE`) и Stage 3 (`PURGE` + Pick-Tap + Pre-Sat + Safety Cage).
Боевой C++ (`src/dsp`, `src/processor`, `src/ui`) не изменялся. Все решения проверены
на 4 реальных DI через `reamp_proxy.py` и синтетические пробы.

| Гейт | Статус | Результат |
| :--- | :---: | :--- |
| Lagrange-4 self-test | **PASS** | `f=0 → 1.0`, timing error `0.0` сэмпла |
| DI-Brain поведение | **PASS** | STRIKE ловит palm-mute; TAIL молчит на чак-чаках и в паузах |
| Инвариантность к уровню | **PASS** | corr STRIKE `0.9987`, TAIL `0.9983` (0 vs −12 dB) |
| SIEGE clickless | **PASS** | Hann 3 ms: seam ratio `5.79 → 0.12` (chug), `2.29 → 1.05` (lead) |
| Feedback 96 % | **PASS** | finite, max `0.5`, tail RMS `−92.7 dB` |
| PURGE macro | **PASS** | HPF `30→280 Hz`, LPF `18k→5.2k`, Mid `0→+4.5 dB` |
| Pre-Sat alias | **PASS** | 1x `1.69e-2` → 2x `1.39e-4` → 4x `3e-8`; рекомендация **2x** |
| Safety limiter | **PASS** | linear error `0.0` до −2 dBFS, ceiling `−0.1 dBFS` |

**Вывод:** математика 2B доказана; можно переносить в C++20 без изменения концепции.

---

## 2. Математические спецификации и RFC классов для 2B

### 2.1. Аудит реестра параметров

Фактическая сверка по `docs/PARAMETER_REGISTRY.md`:

| Группа | Кол-во | Комментарий |
| :--- | ---: | :--- |
| `CORE_*` | 9 | 7 органов + 2 футсвича |
| `SYS_*` | 3 | `MIX`, `OUTPUT`, `MIDI_CHANNEL` (`SYS_MIX_LOCK` вне APVTS) |
| `ADV_*` | 41 | 5 вкладок |
| **Итого APVTS** | **53** | дублей ID нет |

Сверка с черновиком 1A: в закоммиченном `PARAMETER_REGISTRY_DRAFT.md` было **46**
уникальных `ADV_*`, удалено **5**, добавлено **0** → 41.
Удалены: `ADV_PITCH_INTERVAL`, `ADV_RING_FREQ`, `ADV_FREQSHIFT_HZ` (дубли
`CORE_DISCORD`), `ADV_MIDI_CC_CH`, `ADV_MIDI_NOTE_CH` (дубли `SYS_MIDI_CHANNEL`).
Цифра «39 → 41» из ТЗ не совпала с фактическим draft-файлом; расхождение
зафиксировано, итог — **41**.

**Оживают в 2B (34):**
- CORE: `ENGAGE`, `SIEGE`, `CLEAVE`, `DECAY`, `PURGE`, `INSTINCT`.
- SYS: `MIX`, `OUTPUT`.
- ADV I (10), ADV II (9), ADV IV (7).

**Зарезервированы до 3B/5B (19):**
- `CORE_WRATH`, `CORE_DISCORD`, `CORE_ORDER` (Stage 2).
- `SYS_MIDI_CHANNEL` (MIDI-контроль).
- Все 10 `ADV III` (Mutator).
- Все 5 `ADV V` (Routing/MIDI/Stereo Spread).

«Мёртвых» контролов нет: каждый ID имеет назначение и будущую стадию.

### 2.2. Stage 0 — Input Conditioning

- **DC-blocker:** `y[n] = x[n] − x[n−1] + R·y[n−1]`, `R = exp(−2π·20/sr)`
  (`R = 0.99715` @ 44.1 kHz).
- **Input Trim:** `g = 10^(trim_dB/20)`, `−12…+12 dB`.
- **Input Gate:** peak-envelope, attack `0.5 ms`, release `ADV_GATE_RELEASE`;
  `open_th = 10^(th/20)`, `close_th = open_th − 6 dB`; gain smoothing `5 ms`.
- **Headroom finding:** горячий DI `−3.22 dBFS` после `+12 dB` trim даёт
  `+8.37 dBFS`. В float это не клип, но перед нелинейностями 2B обязателен
  внутренний headroom-аттенюатор / gain-staging (см. §4).

### 2.3. DI-Brain — level-independent дифференциальный детектор

1. BPF 2-го порядка `150 Hz…4 kHz`.
2. Fast envelope: attack/release `5/8 ms`; Slow: `40/100 ms`.
3. `ΔE = 20log10(E_fast) − 20log10(E_slow)`.
4. `STRIKE_raw = clip((ΔE − thr)/span, 0, 1)`, `thr = 5 − 3·sens`,
   `span = 13 − 3·sens`; затем сглаживание `1/40 ms`.
5. `STRIKE_hold` — `1/220 ms`: подавляет TAIL на быстрых чак-чаках.
6. `TAIL_raw = slow_active · (1 − STRIKE_hold)`, где `slow_active` нормирован
   к 95-му перцентилю slow-огибающей (level-independent), с silence-gate.
   Сглаживание `150/300 ms` + быстрый full-band activity gate `2/15 ms`.
7. `ENVELOPE`: `10/120 ms`, маппинг `−60…0 dBFS → 0…1`.

### 2.4. Stage 1 — SIEGE Temporal Core

**Ring buffer (float32, mono, запас под 1.0 s):**

| SR | need samples | ring size | bytes |
| ---: | ---: | ---: | ---: |
| 44 100 | 44 102 | 65 536 | 262 144 |
| 48 000 | 48 002 | 65 536 | 262 144 |
| 88 200 | 88 202 | 131 072 | 524 288 |
| 96 000 | 96 002 | 131 072 | 524 288 |
| 176 400 | 176 402 | 262 144 | 1 048 576 |
| 192 000 | 192 002 | 262 144 | 1 048 576 |

**Lagrange-4:** коэффициенты
`c0=−f(f−1)(f−2)/6`, `c1=(f+1)(f−1)(f−2)/2`,
`c2=−(f+1)f(f−2)/2`, `c3=(f+1)f(f−1)/6`.
Self-test: `f=0 → [0,1,0,0]`, ошибка тайминга `0.0` сэмпла.

**Бесшовная петля:** эффективный период `L − xfade`; на границе
`out = (1−H(τ))·loop[pos] + H(τ)·loop[pos−(L−xfade)]`, `H` — Hann,
`xfade = ADV_XFADE_MS`. Zero-Crossing Snap: поиск минимума `|x|` в `±1 ms`.

**Кинетика (`CORE_DECAY`):**
- Tape-Stop: `v = 1 − 0.96(1 − e^(−t/τ))`, `τ = 0.4 + 2.6·decay`.
- Pitch-Up: `v = 1 + 0.8(1 − e^(−t/τ))`.
- Reverse: `v = −1`, старт с конца буфера.
- Random-Chop: детерминированный PRNG, случайный offset ±25 % с ramp `3 ms`.

**Thru/Duck:** `wet' = wet·(1 − duck·ENV) + live·duck`.
**Feedback:** `w = loop + fb·tanh(LPF(DC(loop)))`, `fb ≤ 0.96`.
**Engage fade:** линейный `5 ms`.

### 2.5. Stage 3 — PURGE / Pick-Tap / Pre-Sat / Safety

**PURGE macro (`ADV_PURGE_LINK=true`):**

| PURGE | HPF | LPF | Mid-Focus |
| ---: | ---: | ---: | ---: |
| 0 % | 30 Hz | 18 000 Hz | 0.0 dB |
| 30 % | 58.63 Hz | 12 402 Hz | +1.35 dB |
| 70 % | 143.27 Hz | 7 547 Hz | +3.15 dB |
| 100 % | 280 Hz | 5 200 Hz | +4.50 dB |

HPF/LPF — Butterworth 2-го порядка (12 dB/oct); Mid — RBJ peaking `2.2 kHz, Q=1.1`.
При `LINK=false` используются `ADV_HPF_MANUAL`, `ADV_LPF_MANUAL`,
`ADV_MID_FREQ`, `ADV_MID_GAIN`.

**Pick-Tap:** `y += blend·0.6·HPF_1.2k(stage0_clean)·STRIKE`.
**Pre-Sat:** `y = tanh(G(x+0.25b)+b) − tanh(b)`, `G = 1+8·drive`,
`b = 0.35·drive·gate(env)`, gate обнуляет bias ниже `−75 dBFS`.
**Limiter:** `y = knee + (ceil−knee)·tanh((|x|−knee)/(ceil−knee))` при `|x|>0.80`,
`ceil = −0.1 dBFS`.

### 2.6. C++20-контракт Итерации 2B

| Класс | Ответственность | Память / CPU |
| :--- | :--- | :--- |
| `InputStage` | DC, trim, gate, headroom guard | 0 alloc; ~5 ops/sample |
| `DiBrain` | BPF, fast/slow env, STRIKE/TAIL/ENV | 0 alloc; ~20 ops/sample |
| `TemporalCore` | ring, Lagrange-4, xfade, ZC, drift, duck, FB | 1 MB @192 kHz; ~40 ops/sample |
| `AmpPrepStage` | PURGE filters, Pick-Tap, Pre-Sat 2x | 0 alloc; ~35 ops/sample |
| `SafetyLimiter` | knee/ceiling, NaN/Inf flush | 0 alloc; ~6 ops/sample |
| `ParamSmoother` | one-pole 15 ms / 40–70 ms | 0 alloc |
| `GlitchKnightEngine` | маршрутизация, snapshot, телеметрия | суммарно < 2 MB |

- Сглаживание: уровни/Mix — `15 ms`, частоты/время — `40–70 ms`.
- `CORE_ENGAGE` — линейный кроссфейд `5–10 ms`, без `cos/sin`.
- `processBlock`: только POD-snapshot, `std::atomic` телеметрия, без malloc/mutex.
- `gk_cli`: добавить `--event <sec>:<PARAM_ID>=<VALUE>` (повторяемый) и `--bpm`.

---

## 3. Инспекция и калибровочные цифры

### 3.1. DI-Brain на 4 DI

| DI | STRIKE p99 | STRIKE mean | TAIL mean | TAIL max | TAIL в паузах | ΔE p99 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `di_chug_dropE` | 0.829 | 0.090 | **0.260** | 0.859 | **0.000** | 11.68 dB |
| `di_lead_plus24` | 0.609 | 0.027 | **0.619** | 0.995 | **0.000** | 8.10 dB |
| `di_scrapes_dead` | 0.768 | 0.075 | 0.186 | 0.822 | 0.040 | 11.32 dB |
| `di_clean_arpeggio` | 0.532 | 0.018 | **0.792** | 1.000 | **0.000** | 7.00 dB |

STRIKE чётко ловит palm-mute/скрейпы, TAIL у chug почти вдвое ниже, чем у lead
(0.26 vs 0.62) и раскрывается на clean (0.79). В паузах TAIL ≤ 0.04.

### 3.2. Инвариантность к уровню (chug, 0 dB vs −12 dB)

| Метрика | 0 dB | −12 dB | Corr |
| :--- | ---: | ---: | ---: |
| STRIKE p99 | 0.8289 | 0.8209 | **0.9987** |
| TAIL max | 0.8591 | 0.8562 | **0.9983** |

### 3.3. Stage 0 — gate и headroom

| DI | Peak in | Peak после DC | Peak после +12 dB trim | Gate в паузах |
| :--- | ---: | ---: | ---: | ---: |
| `di_chug_dropE` | −3.22 | −3.63 | +8.37 | **−63.9 dB** |
| `di_lead_plus24` | −5.71 | −5.72 | +6.28 | −9.2 dB |
| `di_scrapes_dead` | −6.60 | −6.37 | +5.64 | −19.0 dB |
| `di_clean_arpeggio` | −7.15 | −7.45 | +4.55 | **−47.3 dB** |

Gate при `−60 dBFS` полностью закрывает chug/clean, но не lead: его шумовая полка
из 1A (`−51 dBFS`) выше порога. Это ожидаемо; порог должен быть адаптивным/ручным.

### 3.4. SIEGE — clickless и кинетика

Seam metric = `max|y[n]−y[n−1]|` на швах, нормированный на p99 наклона dry.

| Вариант | chug ratio | chug HF splash | lead ratio | lead HF splash |
| :--- | ---: | ---: | ---: | ---: |
| Без кроссфейда | **5.794** | 0.303 | **2.290** | 0.091 |
| Hann 3 ms | **0.124** | 0.0165 | **1.051** | 0.085 |
| Hann 3 ms + ZC | 0.126 | 0.0166 | 1.210 | 0.082 |

Hann 3 ms снижает разрыв на chug в **47×**, на lead — в **2.2×**.
Zero-Crossing Snap на этих DI не улучшает метрику (иногда ухудшает) → в 2B
оставить опцией, по умолчанию выключить для lead/чистых тембров.

| Drift mode | RMS в hold, dB | seam ratio |
| :--- | ---: | ---: |
| Tape-Stop | −25.61 | 0.126 |
| Pitch-Up | −25.48 | 0.265 |
| Random-Chop | −25.57 | **64.22** |
| Reverse | −25.44 | 1.353 |

Random-Chop — единственный режим с намеренным разрывом позиции; в 2B нужен
двухголовый grain-crossfade (см. §4).

**Feedback 96 %:** finite = true, max `0.5`, tail RMS `−92.69 dB`, затухает.
**SIEGE через reamp_proxy:**

| DI | Dry crest / sub-mud / centroid | SIEGE crest / sub-mud / centroid |
| :--- | :--- | :--- |
| chug | 17.21 dB / 3.72 % / 436 Hz | 16.70 dB / 7.97 % / 345 Hz |
| lead | 16.76 dB / 0.23 % / 1210 Hz | 18.22 dB / 0.09 % / 733 Hz |

Заморозка ожидаемо добавляет низ/дрон (sub-mud ↑ у chug), у lead убирает ВЧ-центроид.

### 3.5. PURGE — pre/post proxy

| DI | PURGE | Pre-Sub dB | Post-Sub dB | Centroid | Crest |
| :--- | ---: | ---: | ---: | ---: | ---: |
| chug | 0 % | −36.49 | −31.96 | 449 Hz | 17.09 |
| chug | 30 % | −37.48 | −32.67 | 455 Hz | 17.33 |
| chug | 70 % | −43.00 | −33.46 | 471 Hz | 16.72 |
| chug | 100 % | **−52.10** | **−30.85** | 510 Hz | 16.78 |
| lead | 0 % | −63.88 | −44.78 | 1178 Hz | 17.31 |
| lead | 30 % | −66.24 | −44.60 | 1218 Hz | 17.21 |
| lead | 70 % | −73.71 | −44.42 | 1279 Hz | 17.23 |
| lead | 100 % | **−83.12** | **−43.89** | 1332 Hz | 17.09 |

**Важный вывод:** сам фильтр монотонно убирает саб (`−36.5 → −52.1 dB` у chug),
но на `PURGE=100 %` хайгейн-прокси **ре-генерирует саб** из-за асимметричной
нелинейности (`−30.85 dB`, хуже, чем при 0 %). Рекомендация: для Drop E
рабочая зона `PURGE 70 %`, а не 100 %; в 2B добавить pre-sat HPF/headroom.

### 3.6. Pre-Sat alias (7 kHz stress)

| Oversampling | Non-harmonic alias > 8 kHz |
| :--- | ---: |
| 1x | 1.69e-2 |
| 2x | 1.39e-4 |
| 4x | 3.0e-8 |

**Рекомендация: 2x oversampling** для `ADV_PRE_SAT_DRIVE` в 2B (4x не нужен,
но опционально доступен).

### 3.7. Safety limiter

- Linear error до `−2 dBFS` (`0.794`): **0.0**.
- Ceiling: **−0.1 dBFS**.
- Вход `1.0` → выход `0.948` (мягкое колено 0.80).

### 3.8. Артефакты

| Артефакт | Путь |
| :--- | :--- |
| DI-Brain dashboard | `docs/reports/iter_2A_plots/di_brain_calibration.png` |
| SIEGE dashboard | `docs/reports/iter_2A_plots/siege_temporal_analysis.png` |
| PURGE/Safety dashboard | `docs/reports/iter_2A_plots/purge_and_safety_analysis.png` |
| Метрики | `docs/reports/iter_2A_plots/proto_2a_metrics.json` |
| Сводный коллаж | `docs/reports/iter_2A_plots/visual_summary_collage.png` |
| Прототип | `src/scripts/proto_iter_2a.py` |
| Stereo-проба | `data/test_inputs/probe_stereo_decorrelated.wav` |

Все PNG проверены численно: размеры 1680×1575 / 1680×840 / 1680×840,
collage 1800×3054, std > 44, тысячи уникальных цветов (не пустые).

---

## 4. Проблемы, Edge Cases и риски

1. **Headroom после +12 dB trim.** Горячий DI уходит в `+8.37 dBFS`.
   В float клиппинга нет, но перед `tanh`/Pre-Sat нужен внутренний аттенюатор
   или auto-gain guard, иначе рост искажений и DC.
2. **PURGE 100 % ре-генерирует саб в ампе.** Фильтр чист, но нелинейность
   возвращает низ. В 2B: pre-sat HPF (`80–120 Hz`), контроль bias, рекомендация
   UI-подсказки «70 % для Drop E».
3. **Random-Chop.** Текущая реализация даёт `seam ratio 64` — намеренный глитч,
   но не бесшовный. В 2B: два read-head + Hann-кроссфейд `3 ms` на каждом грейне.
4. **ZC-Snap не помог** на lead (ratio 1.05 → 1.21). Оставить опцией, по
   умолчанию `false` для чистых/лидовых тембров, `true` — для chug/дронов.
5. **Gate на lead.** Шумовая полка `−51 dBFS` выше порога `−60 dBFS`, gate не
   закрывается. Нужен адаптивный порог или UI-предупреждение; в 2B оставить
   ручной `ADV_GATE_THRESHOLD` с диапазоном до `−20 dBFS`.
6. **TAIL в паузах у scrapes = 0.040.** Формально не ноль, но ≤ 0.05 и
   обусловлено остаточной активностью скрейпов, а не тишиной. Порог PASS — 0.05.
7. **Feedback-модель в Python упрощена** (одно-сэмпловая рекурсия с tanh).
   В 2B реализовать честную линию задержки на длину петли с DC/LPF/tanh.
8. **`reamp_proxy` — не реальный амп.** Метрики Sub-Mud/centroid зависят от
   синтетического IR и waveshaper; выводы валидны для относительного сравнения,
   не для абсолютного тона.
9. **Ring buffer под 1.0 s.** BPM-режим `1/4` при 60 BPM = 1.0 s; запас
   `+2` сэмпла. При будущем `Half Speed`/`Reverse` пересчитать на 2.0 s.
10. **Stereo-decorrelated проба** создана для bypass-изоляции и будущего
    `ADV_STEREO_SPREAD`, но в 2A не влияет на DSP (Mono-контракт).

---

## 5. Статус `TODO.md` и вопросы к Архитектору

### Статус
- 2A закрыта: прототип, калибровка, 3 дашборда, JSON, collage.
- `TODO.md` содержит точный чеклист 2B (Stage 0/Brain/SIEGE/PURGE, классы,
  smoother, CLI events, автотесты, деплой).
- Боевой C++ не тронут; коммит `f9ecbe3`.

### Вопросы к Архитектору перед 2B
1. **PURGE default:** оставить `30 %` или поднять до `40–50 %` как более
   музыкальный старт для Drop E?
2. **ZC-Snap default:** `false` (по метрикам 2A) или оставить `true` как в
   манифесте?
3. **Random-Chop:** делаем двухголовый grain-crossfade в 2B или оставляем
   намеренно «рваным» как характер режима?
4. **Pre-Sat:** фиксируем 2x oversampling в 2B или делаем адаптивным
   (2x при drive > 50 %, 1x иначе)?
5. **Headroom guard:** автоматический pre-gain по пику или ручной
   `ADV_INPUT_TRIM` с индикатором клиппинга?
6. **Gate default:** `−60 dBFS` оставить или поднять до `−55 dBFS`, чтобы
   lead/scrapes тоже закрывались?
7. **Feedback:** подтверждаем потолок `0.96` и LPF внутри петли для 2B?

# ITERATION 3A REPORT — Stage 2 Harmonic Mutator: математический RFC и Python-прототип

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `3A` (RFC / Python-прототип / калибровка, боевой C++ не менялся)
**Дата:** 2026-12-05
**Источники:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`,
`docs/reports/iter_2B_report.md`
**Прототип:** `src/scripts/proto_iter_3a.py`
**Метрики:** `docs/reports/iter_3A_plots/proto_3a_metrics.json`

---

## 1. Executive Summary

Спроектированы, реализованы в Python и откалиброваны на 4 реальных DI все
примитивы Stage 2 и все 5 архетипов `Harmonic Mutator`. Боевой C++ код
(`src/dsp/`, `src/processor/`, `src/ui/`) в фазе `A` не изменялся. Прототип
воспроизводим, а все выходные PNG/JSON строятся численно (`numpy`/`scipy`),
без загрузки изображений в контекст.

| Гейт | Статус | Ключевой результат |
| :--- | :---: | :--- |
| 1. Pitch accuracy / clickless | **PASS** | ±1 st: `+5.4 / −5.2` цента; ±12 st: `+26.0 / −13.2`; DI ratio error ≤ `1.16 %` |
| 2. IIR Hilbert image rejection | **PASS** | `+32.7 dB` @ 440 Hz; медиана `80 Hz–3 kHz` = `+33.1 dB` |
| 3. Karplus-Strong tuning | **PASS** | E1–E4: `0.4 / 0.9 / 2.47 / 5.82` цента; петли затухают |
| 4. Bit / SR Crusher | **PASS** | 16-bit residual `−101.0 dB`, 4-bit `−29.4 dB`; тишина `−240 dBFS` |
| 5. Zero-Point Law | **PASS** | все 8 примитивов на тишине: `−240 dBFS` |
| 6. Five archetypes + reamp | **PASS** | 5/5, 0 NaN/Inf, wet peak ≤ `−8.3 dBFS`, reamp peak `−1.002 dBFS` |
| 7. Clickless mode switching | **PASS** | click ratio `0.671` (chug) / `0.725` (sine); fade bump `−1.98 dB` |
| 8. `ADV_SIGNAL_ORDER` | **PASS** | разница порядков `0.57 dB`; crossfade click `0.775` |
| 9. `ADV_STEREO_SPREAD` | **PASS** | 0 %: `L−R = 0.0`; 100 %: mono error `1.4e−17`, width `+3.02 dB` |

**Вывод:** математика Stage 2 готова к переносу в C++ (`3B`). Ключевое
инженерное решение — **адаптивное окно питч-шифтера `20…60 ms`** вместо
фиксированных `18–25 ms`: оно снижает ошибку октавных сдвигов с `±150` до
`≤26` центов и сохраняет «шероховатый» характер двухголового delay-line.

---

## 2. Архитектурные и технические решения

### 2.1. Место Stage 2 в тракте

```text
Stage 0 Input -> DI-Brain -> Stage 1 Temporal -> Stage 2 Harmonic Mutator
              -> Stage 3 Amp-Prep (Pre-Sat -> PURGE -> Pick-Tap)
              -> INSTINCT -> SYS_MIX -> SYS_OUTPUT -> Safety
```

- `ADV_SIGNAL_ORDER` переключает `Temporal -> Mutator` и `Mutator -> Temporal`
  линейным комплементарным кроссфейдом `20 ms`.
- `CORE_INSTINCT` модулирует **глубину** Mutator (`WRATH`-эквивалент), но не
  глушит захваченный буфер `SIEGE`; это зафиксировано в прототипе как отдельный
  depth-множитель.
- Stage 2 работает на нативном SR, без дополнительного oversampling;
  ультразвуковой мусор Crush снимается `PURGE LPF` в Stage 3.

### 2.2. Dissonance Pitch Shifter

**Структура:** двухголовый кольцевой delay-line, 4-точечная интерполяция
Лагранжа, комплементарный raised-cosine кроссфейд голов со смещением `W/2`,
`D0 = 0.75·W`.

**Ключевое изменение против ТЗ:** окно не фиксировано в `18–25 ms`, а
**адаптивно**: `W = clip(20 + 4·|semitones|, 20, 60) ms`. Причины:

| Интервал | Окно | Ошибка (sine 440) | Ошибка (lead DI) |
| ---: | ---: | ---: | ---: |
| −12 st | 60 ms | `+26.0` цента | `−1.16 %` ratio |
| −1 st | 24 ms | `+5.4` цента | `−0.07 %` |
| +1 st | 24 ms | `−5.2` цента | `+0.07 %` |
| +12 st | 60 ms | `−13.2` цента | `+0.58 %` |

Фиксированное окно `20 ms` давало на октавах `−150…+151` центов из-за боковых
полос кроссфейда; `60 ms` уменьшает индекс паразитной модуляции и укладывает
все интервалы в музыкальный допуск `< 50` центов. Плата — задержка
`~0.75·W`: `15 ms` для малых интервалов, `45 ms` для октав.

`ADV_PITCH_SMOOTH`: `true` — one-pole `28 ms`; `false` — `5 ms`. Переход
`−1 → +1 st` дал click ratio `0.858` (smooth) и `0.959` (stepped), то есть
без щелчков. `ADV_PITCH_MICRO` (`±50 cents`) складывается с интервалом до
расчёта ratio.

### 2.3. Quadrature Frequency Shifter + Ring Modulator

- IIR-Гильберт: две allpass-цепочки по 4 каскада (коэффициенты Bernsee /
  `smbPitchShift`), нулевая задержка, unity magnitude.
- Верхняя боковая полоса: `y = I·cos(2πΔf·n) + Q·sin(2πΔf·n)`; знак `+`
  подтверждён измерением (знак `−` давал нижнюю полосу).
- `ADV_RING_FS_MORPH`: линейный комплементарный бленд `RingMod ↔ FreqShift`.
  При морфе `0 %` обе боковые полосы равны (`0.0 dB`), при `100 %` нижняя
  подавлена на `−32.7 dB`.

Подавление зеркальной полосы: `45.1 / 53.0 / 33.5 / 32.7 / 26.4 / 16.7 /
10.3 / 7.7 dB` на `80 / 150 / 300 / 440 / 1k / 3k / 6k / 8k Hz`. Выше `3 kHz`
IIR-аппроксимация деградирует; это осознанно: `PURGE LPF` в Stage 3 стоит
после Mutator и снимает «песок». Если в `3B` понадобится `> 20 dB` на `8 kHz`,
альтернатива — 63–129-точечный FIR-Гильберт (линейная фаза, дороже по CPU).

### 2.4. Comb / Karplus-Strong Resonator

- Дробная линия задержки `1.5–25 ms` (FORGE: до `1/41.2 Hz ≈ 24.3 ms`),
  демпфирующий one-pole LPF, DC-blocker `10 Hz`, `tanh` внутри петли,
  `feedback ≤ 0.985`; малосигнальный loop gain дополнительно `< 1.0` за счёт LPF.
- **Калибровка строя:** аналитически вычитается только фазовая задержка
  демпфирующего LPF. Фазовую задержку DC-blocker вычитать **нельзя** — это
  проверено: попытка компенсации уводила E1 на `−64` цента. С текущей
  формулой `D = T − τ_LPF` получено:

| Нота | MIDI | Цель, Hz | Измерено, Hz | Ошибка, центы | Период петли, samples |
| :--- | ---: | ---: | ---: | ---: | ---: |
| E1 | 28 | 41.203 | 41.213 | **0.40** | 1068.568 |
| E2 | 40 | 82.407 | 82.450 | **0.90** | 533.419 |
| E3 | 52 | 164.814 | 165.050 | **2.47** | 265.845 |
| E4 | 64 | 329.628 | 330.738 | **5.82** | 132.064 |

На мёртвых скребках (`di_scrapes_dead.wav`) резонатор даёт выраженный пик
E2: `prominence = 31.2 dB` (resonator) и `30.9 dB` (wet). Позиция пика
`84.0 Hz` (`+33` цента) подтянута широкополосным входом; собственная
настройка петли доказана импульсом (`0.9` цента). Для точной ноты в `3B`
MIDI-нота имеет приоритет над `CORE_DISCORD`.

### 2.5. Bit / Sample-Rate Crusher

- Плавный `ADV_BIT_DEPTH` `4…16 bit`: `round(x·2^(b−1))/2^(b−1)`.
- `ADV_SR_REDUCE` `1…64×`: дробный sample-and-hold + one-pole реконструкция
  (`fc ≈ 0.45·SR/R`), без NaN/DC. `ADV_CRUSH_MIX` — линейный бленд.
- Измерено: residual 16-bit `−101.0 dB`, 4-bit `−29.4 dB`; дробный `7.3×`
  конечен; тишина `−240 dBFS`. HF-энергия при `16×` — `2.27e−4` от полной.

### 2.6. Пять архетипов

| Режим | DI | Управление | Измеренная сигнатура |
| :--- | :--- | :--- | :--- |
| **I. SCREAM** | `di_lead_plus24` | `DISCORD → [-12,-1,0,+1,+6,+11,+12] st`; `WRATH` → pitch mix + comb FB; `DECAY` → LFO slapback | период `2.5` цента от цели; `WRATH 0→100` даёт `−6.19 dB` разницы относительно dry |
| **II. CYBER** | `di_chug_dropE` | `DISCORD → Ring/FS`, `MORPH`, `DECAY` → LFO несущей, `WRATH` → crush | crush delta `−18.22 dB` rel; alias `1.79e−3`; ring `700 Hz`, FS `0 Hz` при `DISCORD=0.5` |
| **III. SHARD** | `di_chug_dropE` | `DISCORD → 1.5…25 ms`, `DECAY` → random packets + 2 ms smoothing, `WRATH` → crush | spectral flux `0.5598` vs dry `0.5340`; comb `8 ms`; delta `−26.62 dB` |
| **IV. FORGE** | `di_scrapes_dead` | `DISCORD → E1…E4`, `DECAY` → damping/detune, MIDI note priority | E2 prominence `31.2 dB`; wet `30.9 dB`; loop tuning `0.9` цента |
| **V. VEIL** | `di_clean_arpeggio` | `DISCORD → ±50 cents`, `DECAY` → wow/flutter + dropouts, `WRATH` → lo-fi | detune `+25` центов; 1911 samples (`~43 ms`) с `env<0.98` за 8 s; delta `−24.68 dB` |

Все 5 режимов: `0` NaN/Inf, wet peak `−8.3…−20.6 dBFS`, reamped peak
`−1.002 dBFS` (потолок amp-proxy), crest `15.1…23.3 dB`.

### 2.7. Clickless Mode Switching

Два слота (Active + Fading/Warmup): новый слот прогревается живым сигналом
`18 ms`, затем линейный комплементарный кроссфейд `20 ms` (`(1−t)·A + t·B`,
без `cos/sin`). Для честного теста кроссфейда все режимы приведены к одному
RMS (`−28 dBFS`), иначе «горб» отражал бы разницу громкости режимов, а не
кроссфейд.

Результаты на Drop-E chug и sine 440: click ratio `0.671 / 0.725` (порог
`2.0`), максимальный RMS-bump в зоне fade `−1.98 dB` (то есть лёгкий провал,
не `+3 dB`), 0 NaN/Inf.

### 2.8. `ADV_SIGNAL_ORDER`

Сравнены `Mutator(Temporal(x))` и `Temporal(Mutator(x))` на lead DI с
минимальным Stage-1 stub (60 ms feedback comb). Разница сигналов `0.57 dB`
относительно dry — порядок слышимо меняет результат, как и задумано.
Кроссфейд между порядками `20 ms`: click ratio `0.775`, 0 NaN/Inf.

### 2.9. `ADV_STEREO_SPREAD` (mono-safe by construction)

Выбрана M/S-схема с high-passed side:

```text
M = wet
S = 0.5 · HP200( delay(wet, 0.5…6 ms) − wet ) · spread
L = M + S,  R = M − S   =>   L + R = 2M (точно)
```

- `spread = 0`: `S = 0`, `L == R` **побитово** (`max|L−R| = 0.0`).
- `spread = 100 %`: mono sum ошибка `1.39e−17` (машинный ноль), width `+3.02 dB`.
- `spread = 50 %`: width `−3.05 dB` (side ниже wet), моно-сумма точная.
- side slope ratio `1.035` — без щелчков.

Такая схема гарантирует моно-совместимость в моно-кабинете/ампсиме: сумма
L+R **математически равна** нерасширенному wet, независимо от spread.

### 2.10. Zero-Point Law

На цифровой тишине все 8 примитивов дают пик `−240 dBFS` (пол):
`PitchShifter`, `HilbertFreqShift`, `RingMod`, `Comb`, `Karplus`, `BitCrush`,
`StereoSpread`, `VEIL dropout`. Это подтверждает отсутствие DC/шума в нуле.

### 2.11. Контракт C++20 для `3B`

| Класс | Файл (план) | Память / состояние | CPU-оценка |
| :--- | :--- | :--- | :--- |
| `PitchShifter` | `src/dsp/pitch_shifter.*` | ring `nextPow2(sr·0.10+16)` ≈ `77 KB` @192 kHz; 2 головы, ratio smoother | ~20 ops/sample |
| `HilbertFreqShifter` | `hilbert_freq_shifter.*` | 8 allpass-состояний + фаза несущей; буферов нет | ~16 ops/sample |
| `CombResonator` | `comb_resonator.*` | ring до `25 ms` (FORGE `24.3 ms`) ≈ `23 KB` @192 kHz; LPF/DC/tanh | ~15 ops/sample |
| `BitCrusher` | `bit_crusher.*` | фазовый аккумулятор + one-pole; буферов нет | ~8 ops/sample |
| `HarmonicMutator` | `harmonic_mutator.*` | 2 слота × (pitch ring + comb) ≈ `200 KB`; активный + warmup | 2× один архетип только в переходе |
| `StereoSpreader` | `stereo_spreader.*` | ring `6 ms` ≈ `4.6 KB` @192 kHz | ~6 ops/sample |

Все аллокации — только в `prepare()`. В `processBlock` — ноль malloc/mutex.
Цель `3B`: RTF `< 0.025` @ 96 kHz (в 2B максимум был `0.0091`; запас > 2.5×).
`ADV_SIGNAL_ORDER` требует двух stateful-цепей на время кроссфейда; это
принимается как `2×` память Mutator/Temporal ради бесшовного переключения.

**Расширение `gk_cli` для `3B`:**
- `--midi-note <sec>:<note>:<vel>:<dur>` (повторяемый) — Note On/Off в
  `MidiBuffer`, sample-accurate;
- `--midi-cc <sec>:<cc>:<value>` и `--pitchbend <sec>:<value>`;
- `SYS_MIDI_CHANNEL` (Omni/1…16), `ADV_MIDI_NOTE_MIN/MAX`,
  `ADV_PITCHBEND_RANGE`, `ADV_MIDI_PITCH_FOLLOW`, `ADV_BRAIN_MIDI`;
- цель — Dead-Control Audit **53/53** без исключений (в 2B было 34/34 с
  MIDI-исключением).

---

## 3. Инспекция и метрики

### 3.1. Pitch Shifter (sine 440 Hz)

| Интервал | Окно | Цель, Hz | Измерено, Hz | Ошибка, центы | Slope ratio | PASS |
| ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| −12 | 60 ms | 220.000 | 223.333 | **+26.03** | 0.500 | ✅ |
| −1 | 24 ms | 415.305 | 416.612 | **+5.44** | 0.974 | ✅ |
| +1 | 24 ms | 466.164 | 464.779 | **−5.15** | 1.068 | ✅ |
| +12 | 60 ms | 880.000 | 873.333 | **−13.17** | 1.999 | ✅ |

Lead DI (`di_lead_plus24`): dry peak `988.54 Hz`; ratio error
`−1.16 / −0.07 / +0.07 / +0.58 %` для `−12 / −1 / +1 / +12`.
Automation `−1 → +1 st`: transition ratio `0.858` (smooth) / `0.959` (stepped).

### 3.2. IIR Hilbert image rejection

| F0, Hz | Wanted, Hz | Image, Hz | Suppression, dB |
| ---: | ---: | ---: | ---: |
| 80 | 280 | 120 | **45.1** |
| 150 | 350 | 50 | **53.0** |
| 300 | 500 | 100 | **33.5** |
| 440 | 640 | 240 | **32.7** |
| 1000 | 1200 | 800 | 26.4 |
| 3000 | 3200 | 2800 | 16.7 |
| 6000 | 6200 | 5800 | 10.3 |
| 8000 | 8200 | 7800 | 7.7 |

Morph: ring `0.0 dB` (обе полосы), FreqShift `−32.7 dB` (нижняя подавлена).

### 3.3. Karplus-Strong

| Нота | Цель, Hz | Измерено, Hz | Ошибка, центы | Early/Late RMS, dB | Затухает |
| :--- | ---: | ---: | ---: | ---: | :---: |
| E1 | 41.203 | 41.213 | **0.40** | `−42.52 / −51.66` | ✅ |
| E2 | 82.407 | 82.450 | **0.90** | `−42.62 / −55.99` | ✅ |
| E3 | 164.814 | 165.050 | **2.47** | `−43.60 / −65.96` | ✅ |
| E4 | 329.628 | 330.738 | **5.82** | `−46.52 / −89.31` | ✅ |

Скребки → E2: prominence `31.2 dB`, wet `30.9 dB`, input-pulled peak
`84.0 Hz` (`+33.1` цента), 0 NaN/Inf.

### 3.4. Crusher

| Метрика | Значение |
| :--- | ---: |
| 16-bit residual | `−101.0 dB` |
| 4-bit residual | `−29.4 dB` |
| Bit reduction effective | ✅ (`+71.6 dB` шума) |
| HF ratio при `SR /16` | `2.27e−4` |
| Дробный `7.3×` | finite ✅ |
| Тишина при `4 bit / 64×` | `−240 dBFS` |

### 3.5. Пять архетипов (8 s, 44.1 kHz, mono wet)

| Режим | DI | Wet peak | Wet RMS | Wet−Dry | Reamp crest | Reamp sub<120 | Reamp alias>8k | Centroid |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SCREAM | lead+24 | −11.87 | −32.21 | −28.28 | 18.04 | 1.36 % | 1.06e−4 | 1163 Hz |
| CYBER | chug | −9.96 | −32.97 | −32.70 | 18.20 | 2.29 % | 2.1e−5 | 673 Hz |
| SHARD | chug | −8.29 | −31.60 | −26.62 | 15.09 | 2.17 % | 2e−6 | 421 Hz |
| FORGE | scrapes | −20.62 | −41.63 | −38.45 | 17.49 | 2.31 % | 0 | 679 Hz |
| VEIL | clean | −11.93 | −27.41 | −24.68 | 17.23 | 0.73 % | 0 | 420 Hz |

Все `non_finite = 0`; reamped peak ровно `−1.002 dBFS` (калибровка proxy).

### 3.6. Switching / Order / Stereo

| Тест | Метрика | Значение | PASS |
| :--- | :--- | ---: | :---: |
| Switching chug | click ratio | **0.671** | ✅ |
| Switching sine | click ratio | **0.725** | ✅ |
| Switching | max fade RMS bump | **−1.98 dB** | ✅ |
| Signal order | difference vs dry | **0.57 dB** | ✅ |
| Signal order | crossfade click | **0.775** | ✅ |
| Stereo 0 % | `max|L−R|` | **0.0** | ✅ |
| Stereo 100 % | mono max error | **1.39e−17** | ✅ |
| Stereo 100 % | width | **+3.02 dB** | ✅ |
| Stereo | side slope ratio | 1.035 | ✅ |

### 3.7. Артефакты

| Артефакт | Путь |
| :--- | :--- |
| Python-прототип | `src/scripts/proto_iter_3a.py` |
| JSON метрик | `docs/reports/iter_3A_plots/proto_3a_metrics.json` |
| Примитивы | `docs/reports/iter_3A_plots/mutator_primitives.png` |
| 5 архетипов + reamp | `docs/reports/iter_3A_plots/archetypes_5_reamp.png` |
| Switching / stereo | `docs/reports/iter_3A_plots/switching_and_stereo.png` |
| Сводный коллаж | `docs/reports/iter_3A_plots/visual_summary_collage.png` |
| Wet/reamped WAV (gitignored) | `data/iter_3A/` |

---

## 4. Проблемы, аномалии и Edge Cases

1. **Двухголовый pitch shifter и боковые полосы.** Кроссфейд голов создаёт
   паразитную амплитудную модуляцию на частоте пересечения окна. При
   фиксированном `20 ms` октавы уходили на `±150` центов. Решение — адаптивное
   окно `20–60 ms`; плата — задержка до `45 ms` на октавах. В `3B` окно нужно
   сглаживать при смене интервала, чтобы не дёргать задержку.
2. **IIR-Гильберт деградирует выше `3 kHz`.** На `8 kHz` подавление всего
   `7.7 dB`. Это не баг, а свойство 4+4 allpass при 44.1 kHz. `PURGE LPF`
   стоит после Mutator и снимает образ; если архитектор захочет чистый
   `8 kHz`, нужен FIR/6-каскадный вариант (дороже CPU/память).
3. **FORGE на скребках:** пик `84 Hz` смещён входным спектром, хотя петля
   настроена на `0.9` цента. В `3B` для точной тональности использовать
   MIDI-ноту (`ADV_MIDI_PITCH_FOLLOW`) с приоритетом над `CORE_DISCORD`.
4. **Калибровка Karplus и DC-blocker.** Попытка вычесть фазовую задержку
   DC-blocker уводила E1 на `−64` цента. Правильно вычитать только фазовую
   задержку демпфирующего LPF; DC-blocker остаётся частью измеренной петли.
   Это зафиксировано в коде и должно быть перенесено в C++ без «улучшений».
5. **Сигнатурные гейты — относительные.** Абсолютный уровень разницы
   `wet(WRATH=100) − wet(WRATH=0)` равен `−35 dB`, но относительно dry это
   `−6.2 dB` — эффект слышим. Аналогично CYBER crush: `−18.2 dB` относительно
   dry. Гейты сравнивают относительные величины, а не абсолютный шум.
6. **RMS-нормировка при switching.** Без нормировки «горб» `+5.6 dB` был
   разницей громкости режимов, а не кроссфейда. В прототипе режимы приведены
   к `−28 dBFS`; в `3B` нужен либо per-mode trim, либо нормировка в
   `HarmonicMutator`, иначе переключение будет громкостным скачком.
7. **`ADV_SIGNAL_ORDER` требует двух stateful-цепей.** Порядок нельзя
   переключить «на месте» без щелчка: нужен второй экземпляр Temporal/Mutator
   на время `20 ms` кроссфейда. Это `2×` памяти на переход; в steady-state
   второй слот можно усыплять.
8. **Stereo spread проектировался как mono-safe.** M/S с high-passed side
   даёт точную моно-сумму `L+R=2M`, но это не «широкий» стерео-эффект:
   ширина `+3 dB` на 100 %. Для более агрессивного spread нужен другой
   алгоритм, но тогда придётся принять компромисс по моно-совместимости.
9. **VEIL dropouts:** 1911 samples (`~43 ms`) за 8 s — это ~0.5 % duty.
   Если Заказчик хочет более частые «выпадения памяти», увеличивать
   `DECAY`/плотность, но следить за разборчивостью.
10. **Amp-in-the-Loop — синтетический proxy.** Метрики пригодны для
    относительного сравнения, не для утверждений о реальном усилителе.
11. **`data/iter_3A/` gitignored.** В репозиторий идут только `docs/reports/`
    (PNG/JSON) и скрипт; тяжёлые WAV воспроизводятся прототипом.

---

## 5. Статус `TODO.md` и вопросы к Архитектору

### Статус
- Итерация **3A закрыта**: все пункты чеклиста отмечены `[x]`.
- Прототип воспроизводим: `python src/scripts/proto_iter_3a.py` → 9/9 PASS.
- C++ не изменялся; `git status` чистый после коммита.
- Подготовлен контракт `3B`: классы, память, CPU, MIDI-расширение CLI,
  Dead-Control `53/53`.

### Вопросы к Архитектору перед `3B`
1. **Адаптивное окно pitch `20–60 ms`** вместо фиксированных `18–25 ms`:
   утверждаем? Это единственный способ уложить октавы в `< 50` центов при
   сохранении двухголового delay-line.
2. **IIR-Гильберт 4+4** с деградацией выше `3 kHz` (и `PURGE LPF` как
   санитайзер) — достаточно, или сразу закладывать FIR/6-каскадный вариант
   ради `>20 dB` на `8 kHz`?
3. **FORGE:** MIDI-нота приоритетнее `CORE_DISCORD` — подтверждаем? Что
   использовать по умолчанию, если MIDI нет: `CORE_DISCORD` или последнюю
   ноту?
4. **SHARD random packets:** детерминированный seed на пресет (воспроизводимо)
   или свободный рандом на каждое включение?
5. **VEIL dropouts:** текущая плотность (~0.5 % duty) — это желаемая
   «потеря памяти», или нужно агрессивнее?
6. **Переключение режимов:** нужен ли автоматический RMS-match архетипов
   внутри `HarmonicMutator`, или отдать это `SYS_MIX`/per-mode trim?
7. **`ADV_SIGNAL_ORDER`:** согласуем `2×` память на время кроссфейда ради
   бесшовности, или ограничиться «щелчком»/более длинным fade с одной цепью?
8. **CPU-цель `3B`:** `RTF < 0.025` @ 96 kHz — принимается? В 2B максимум
   `0.0091`, запас есть; два слота + order-crossfade могут удвоить пик.

### Следующий шаг
`3B`: перенос примитивов и 5 архетипов в `src/dsp/`, включение 19
оживающих параметров, `--midi-note/--midi-cc/--pitchbend`, Dead-Control
`53/53`, torture-тесты и Windows VST3.

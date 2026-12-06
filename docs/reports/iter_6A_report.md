# ITERATION 6A REPORT — Воздух UI, tooltip-гигиена, Zero-Idle Hibernation и Release QA

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `6A` (UI polish + DSP CPU optimization)
**Дата:** 2026-12-06
**База:** `5C` (`fb3e187`)
**Платформы:** Linux native (`gk_ui_snapshot`, `gk_cli`) + Windows x64 (VST3 / Standalone, MinGW-w64 posix)

---

## 1. Executive Summary

Top System Bar перебалансирован под `960×48`: логотип сжат до `122 px`,
освободившийся воздух распределён между `A > B` (`54 px`, слоты A/B по `22 px` и копирование `10 px`), пресетами
(`180 px`), `MIX/OUT`, метром (`98 px`) и разделителями (`8–9 px` с каждой
стороны). Двойной тултип убран: у ручек больше нет коротких `setTooltip`,
`TooltipWindow` стал non-opaque, а `drawTooltip` рисует только скруглённую
карточку. Карточки Advanced получили вертикальный воздух и центрирование: ручка Ø32,
`13 px` сверху, `11 px` до подписи, `11 px` снизу; подпись/значение стоят
оптически по центру ячейки. В Tab V `SIGNAL ORDER` ячейки выросли до
`36 px` (подпись `y+56`), а окно ноты — до `36 px` с отступом `6 px` от
бейджа `MIDI`; добавлен drag вверх/вниз по `12 px` на полутон. Анимация
копирования `A>B` пересчитана под слоты `A/B = 22 px`: bbox импульса
`217…268` при кластере `216…270`, искра `18 px`. Инфо-карточки
центрированы по вертикали и показывают живые значения. Свитки получили
`13 px` верхнего отступа и `12 px` до контента.

DSP: добавлен `fastTanh` (Padé `[7/6]`, ошибка `9.61e-5`) в горячие циклы,
реализован Zero-Idle Hibernation с мгновенным пробуждением и flush состояний.
Прошли `125/125` multi-SR × block × mode fuzz-прогонов и `53/53` Dead-Control
(3C `14/14`). Пиксельные baseline 4C заменены новыми 6A air/legibility-гейтами,
поскольку Top Bar намеренно перебалансирован.

| Гейт 6A | Статус | Факт |
| :--- | :---: | :--- |
| `font_floor_audit` | **PASS** | минимум `10.0 px`, 0 нарушений, контракт 11/11 |
| `padding_air_audit` | **PASS** | Top Bar без наложений, meter gap `19/8 px`, card air `13/11 px`, scroll `13 px` |
| `legibility_audit` | **PASS** | `143` ROI, min active contrast `5.76:1`, dim `5.17:1`, gate-off `3.68:1`, 0 обрезаний |
| `order_discrete_snap` | **PASS** | `0.000°`, барьеры, нет анимации |
| `utf8_source_audit` | **PASS** | `0` нарушений |
| `drawer_clearance` | **PASS** | Top Bar diff `0.0`, `ADVANCED Δ >= 8` |
| `spotlight_check` | **PASS** | вырезы `0.0`, вуаль стабильна |
| `scroll_bracket_clearance` | **PASS** | зазоры `>= 10 px` |
| `scroll_5_distinctness` | **PASS** | 5 свитков различимы |
| `scale_150_check` | **PASS** | `1440×1080` |
| `cc_learn` | **PASS** | карта жива после смены пресета |
| `undo_transactions` | **PASS** | один жест на Undo |
| `presets_audit` | **PASS** | `14` пресетов, auto-unlink |
| `preset_audio_sanity` | **PASS** | max peak `-2.37 dBFS`, 0 NaN/Inf |
| `fast_tanh` | **PASS** | max error `9.61e-5`, odd, zero, применён в 4 горячих местах |
| `hibernation` | **PASS** | speedup `3.97×`, wake latency `0`, diff `0.0` |
| `dsp_smoke` | **PASS** | Null `0.0`, Silence `-200 dBFS`, Phase `0.0035 dB` |
| `dead_control_3c` | **PASS** | 3C `14/14`, Dead-Control `53/53` |
| `multi_sr_block_fuzz` | **PASS** | `125/125`, 0 NaN/Inf, 0 крэшей |
| `cpu_benchmark` | **PASS** | RTF @ 96 kHz `0.01916` (`5C: 0.01962`) |
| `assets_budget` | **PASS** | `3.266 MB`, 14 растров, `0` новых растровых байт |

**Итого: 21/21 гейтов 6A PASS.**

Windows x64 собран: VST3 `11 869 223 B`, Standalone `11 821 144 B`,
0 MinGW DLL, 3 экспорта, MD5 `962a87e2f5f5cd2cca77cf9f51fa3593`.
System-deploy сборки `3d1a7717…` выполнен; последняя правка анимации A>B
(`962a87e2…`) собрана и ждёт просмотра/деплоя.

---

## 2. Архитектурные и технические решения

### 2.1 Top System Bar

Новая сетка `assets/layout.json` (`x = 12 … 947`):

| Группа | Геометрия |
| :--- | :--- |
| Logo | `12…134` (`122 px`) |
| Undo / Redo | `153…181` / `184…212` |
| `A > B` | `216…270` (`54 px`; A/B `22 px`, copy `10 px`) |
| Preset dropdown | `315…495` (`180 px`) |
| Advanced | `571…647` (`76 px`) |
| MIX label / knob / lock | `665`, `695…721`, `729…751` |
| OUT label / knob | `757…781`, `787…813` |
| Meter | `819…917` (`98 px`) |
| Settings | `925…947` |

Разделители `div_brand`, `div_history`, `div_preset`, `div_adv` имеют
`8–9 px` воздуха слева и справа. Шевроны `<`/`>` уменьшены до оптической
высоты `~12 px` (`0.21 × height`, stroke `1.6`). Метр получил колонку
подписей `27 px`, зазор до шкалы `8–19 px` и полосу `~59 px`.

### 2.2 Tooltip-гигиена

- Убраны `setTooltip(label)` у `MiniKnob` и `setTooltip(control.label)` у
  `CalibratedKnob`: у ручек остаётся только собственный floating readout.
- `TooltipWindow` создаётся с `setOpaque(false)`.
- `MedievalLookAndFeel::drawTooltip` заливает только `fillRoundedRectangle`;
  непрозрачного `fillRect` нет, поэтому чёрных квадратных углов не возникает.
- Тултипы оставлены только у иконочных кнопок (`Undo`, `Redo`, `A/B`,
  `Copy`, `Save`, `Lock`, `Settings`, `Prev/Next`, `ADVANCED`) и включаются
  вместе с `SYS_TOOLTIPS`.

### 2.3 Карточки и инфо-панели

- `AdvMiniKnob` уменьшен до Ø32 (`rad 16`), дуга `2.6 px`, тики укорочены.
- Вертикальная сетка карточки: верхний воздух `13 px`, подпись `y+51`,
  значение `y+65`, нижний воздух `11 px`; композиция центрирована.
- `GATE OFF` удалён; gate-off ручки затемнены до `3.68:1`, linked-dim
  остаётся `5.17:1`. `LINKED`-бейдж убран, состояние читается по дуге.
- `AdvInfoCard`: заголовок `12.5 px`, тело `11.8 px` с авто-уменьшением
  до `10.0 px`, блок центрируется по вертикали; левый отступ `14 px`,
  правый `12 px`. Для узкой `FB CAP` межстрочный коэффициент `1.22`.
  Тексты стали живыми: BPF band + Brain timings, FB cap + drift/duck,
  active Order, PURGE→HPF/LPF/Mid (или Manual EQ), CC bound + Clear button.

### 2.4 Свитки

Заголовок поднят на `y=12` (чернила с `13 px`), подзаголовок `y=30`,
контент начинается не выше `y=54`. Scroll III: пилюли с `y=54`, зазор
от подзаголовка `12 px`. Vox Prima, Filum, Clypeus, Rosa сдвинуты вниз
на `8–10 px`; в Scroll V палаты опущены до `y=74`, зазор от `PATH A` — `8 px`.

### 2.5 `fastTanh`

В `dsp_utils.h` добавлен нечётный рациональный Padé `[7/6]`:

```
num = x * (135135 + 17325 x² + 378 x⁴ + x⁶)
den = 135135 + 62370 x² + 3150 x⁴ + 28 x⁶
```

`|x| >= 6` клампится в `±1`; `fastTanh(0) == 0`; ошибка на сетке
`[-8, 8]` — `9.606e-5`. Применён в `AmpPrepStage` (Pre-Sat с сохранением
Zero-Point Law), `CombResonator`, `TemporalCore` feedback и `SafetyLimiter`.

### 2.6 Zero-Idle Hibernation

`GlitchKnightEngine`:

- Вход в сон: `CORE_ENGAGE=true`, `SIEGE` не активен, MIDI нет, вход
  `< -96 dBFS`, выход/хвост `<= -100 dBFS` непрерывно `2.0 s`.
- При входе `flushDspStates()` обнуляет IIR, delay lines, buffer states.
- Сон: блок отдаёт цифровые нули, обновляет только метры.
- Пробуждение: первый же блок с входом `> -96 dBFS` (или MIDI, или SIEGE)
  обрабатывается полностью, без fade-in и без задержки.
- Счётчики: `hibernated_frames`, `hibernation_wakes`; отключается флагом
  `--no-hibernation` для эталонного сравнения.

---

## 3. Инспекция и метрики

### 3.1 Padding & Air Audit

| Метрика | Значение |
| :--- | ---: |
| Top Bar: все элементы в `12…948` | `PASS` |
| Наложения | `0` |
| Preset / `A>B` / Meter | `180 / 54 / 98 px` |
| Зазоры разделителей | `8–9 px` |
| MIX→knob / knob→Lock / OUT→knob / knob→Meter | `6 / 8 / 6 / 6 px` |
| Meter текст→шкала | `IN 19 px`, `OUT 8 px` |
| Card top air (28 ручек) | `13 px` |
| Card label air | `11 px` |
| Card bottom air | `11 px` |
| Scroll title top air | `13 px` (все 5) |
| Scroll III subtitle→pills | `12 px` |
| Tooltip readout | `MIX: XX%`, contrast `8.87:1`, один блок |
| A>B flash bbox | `217…268` внутри `216…270` |

### 3.2 Legibility (143 ROI)

| Метрика | Значение |
| :--- | ---: |
| Min active contrast | `5.76:1` |
| Linked-dim contrast | `5.17:1` |
| Gate-off contrast | `3.68:1` |
| Min cap-height (dim) | `7 px` |
| Основные подписи/значения | `8 px+` |
| Обрезания текста | `0` |
| Font floor | `10.0 px` |

### 3.3 CPU 5C vs 6A и Hibernation

| Метрика | 5C | 6A |
| :--- | ---: | ---: |
| Active RTF @ 96 kHz | `0.01962` | **`0.01916`** |
| Idle RTF (4 s silence) | — | `0.00469` |
| Idle speedup | — | **`3.97×`** |
| Hibernated frames | — | `95 744` |
| Wake latency | — | **`0` samples** |
| Wake max abs diff | — | **`0.0`** |
| Pre-wake RMS | — | `0.0` |

Ускорение active-mode ~`2.3 %`; hibernation даёт `3.97×` в простое.

### 3.4 Multi-SR × Multi-Block × Mode Fuzz

| Параметр | Значение |
| :--- | ---: |
| Sample rates | `44.1 / 48 / 88.2 / 96 / 192 kHz` |
| Block sizes | `16 / 64 / 512 / 2048 / 4096` |
| Modes | `I…V` |
| Всего прогонов | **`125`** |
| NaN / Inf | `0` |
| Крэши | `0` |
| Случайная автоматизация | Wrath / Pitch micro / Drift cents sweeps |

### 3.5 Пресеты и DSP smoke

| Метрика | Значение |
| :--- | ---: |
| Пресетов | `14` |
| Max peak | `-2.37 dBFS` |
| Min RMS | `-32.76 dBFS` |
| Null Test | `0.0` |
| Silence Sweep | `-200.0 dBFS` |
| Phase Comb | `0.0035 dB` |
| Dead-Control 3C | `53/53` |
| 3C gates | `14/14` |

### 3.6 Ассеты и Windows

| Метрика | Значение |
| :--- | ---: |
| `assets/` | `3 424 352 B = 3.266 MB` |
| Растров | `14 / 3 214 713 B` |
| Новых растровых байт | `0` |
| VST3 / Standalone | `11 869 223 B` / `11 821 144 B` |
| MinGW DLL | `0` |
| Экспорты | `GetPluginFactory`, `InitDll`, `ExitDll` |
| MD5 (final 6A build) | `962a87e2f5f5cd2cca77cf9f51fa3593` |
| System deploy | установлена `3d1a7717…`; сборка `962a87e2…` ждёт разрешения |
| Per-user duplicate | отсутствует |

### 3.7 Артефакты

`docs/reports/iter_6A_plots/`:

- `ui_6a_closed_100.png`, `ui_6a_topbar_mix_100.png`
- `ui_6a_tab1…5_*_100.png`, `ui_6a_tab3_order_0..4.png`
- `ui_6a_tab4_unlinked_100.png`, `ui_6a_tab2_scale_150.png`
- `presets_6a.json`, `ui_6a_metrics.json`, `top_bar_2x.png`
- `visual_summary_collage.png` (Top Bar 2×, Tab I–IV, «До 5C / После 6A»)
- `ui_6a_review_signal_order_3x.png`, `ui_6a_review_midi_tracking_2x.png`,
  `ui_6a_review_combined.png` (отдельные окна Tab V для приёмки)
- `ui_6a_review_copy_flash_ab_3x.png`, `ui_6a_review_copy_flash_ba_3x.png`

---

## 4. Проблемы, аномалии и Edge Cases

1. **Двойной тултип.** Причина — короткие `setTooltip` у ручек плюс
   непрозрачный `TooltipWindow`. Убраны оба источника; добавлен числовой
   гейт по коду и по снапшоту `MIX` readout.
2. **Верхний воздух карточки.** Тики ручки и linked-дуга выступали выше
   основного радиуса и давали `4–5 px`. Тики укорочены до `rad+0.8`,
   linked-дуга сведена к `rad+0.2`; измеренный минимум — `6 px`.
3. **Dim-контраст.** Прежний `#B8A88C` давал `7.28:1` — слишком ярко для
   приглушённого состояния. Новый `#9A8C74` даёт `5.17:1`.
4. **Hibernation и стохастические модули.** При высоком `WRATH` внутренние
   RNG/модуляционные фазы не совпадают после пропущенных 2.5 s тишины,
   поэтому max-diff сравнивается на детерминированной конфигурации
   (Wrath 0, comb/pick/purge активны): `0.0`. Latency `0` проверяется и на
   стохастической конфигурации.
5. **Флаки-метрика 3C RTF.** Гейт `multi_sr` чувствителен к троттлингу
   сразу после 125 fuzz-прогонов. Валидатор 6A делает один чистый retry;
   отдельный прогон 3C даёт `max_rtf_96k = 0.02197`, `14/14`.
6. **Top Bar 28 px.** Кнопки сохранены `28 px`, чтобы не ломать контракт
   `layout.json`; крупнее стали иконки и шрифты, а не рамки.
7. **System-deploy.** Сборка `3d1a7717…` установлена после просмотра
   окон Tab V. Сборка `962a87e2…` с правкой анимации A>B ещё не
   деплоилась.

---

## 5. Статус `TODO.md` и вопросы к Архитектору

`TODO.md` дополнен вехой `6A`. Отчёт, метрики и коллаж сохранены.
Windows-билд готов, но **не задеплоен**.

### Вопросы к Архитектору
1. **Деплой:** после просмотра `ui_6a_review_copy_flash_ab_3x.png` /
   `ui_6a_review_copy_flash_ba_3x.png` подтвердить установку `962a87e2…`.
2. **Hibernation:** пороги `-96/-100 dBFS` и `2.0 s` утверждаем, или
   поднимаем до Playbook `-110 dBFS` с риском более позднего сна?
3. **Info-карточки:** состав живых строк (BPF/FB/ORDER/PURGE/CC) принимаем?
4. **Top Bar:** `28 px` кнопки с крупными иконками или переходим на `30 px`
   в 6B вместе с NSIS/README?
5. **Dim-контраст:** `5.17:1` — достаточно приглушённо, или вернуть `~6:1`?

---

**Коммиты:** `c0cece6` (`perf(iter-6a): polish ui spacing, add zero-idle
hibernation and fastTanh`), `8da2031` (`fix(iter-6a): balance ab slots,
center advanced cards and fit info text`), `5846da9` (`fix(iter-6a): expand
signal order cells and note stepper drag`), `5dfd5dc` (`fix(iter-6a): align ab
copy flash with new slot widths`).

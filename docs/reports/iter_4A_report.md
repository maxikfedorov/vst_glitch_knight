# ITERATION 4A REPORT — Лицевая панель: RFC, CV-калибровка ассетов, `layout.json` и Python-мокап

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `4A` (RFC / CV-калибровка / мокап; боевой C++ UI не менялся)
**Дата:** 2026-12-05
**Источники истины:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`,
`docs/PLUGIN_PLAYBOOK.md` §5, `docs/reports/iter_1A_report.md` §3.2,
`docs/reports/iter_3C_report.md`
**Скрипты:** `src/scripts/calibrate_assets.py`, `src/scripts/render_ui_mockup_4a.py`
**Метрики:** `docs/reports/iter_4A_plots/ui_rfc_4a_metrics.json`,
`docs/reports/iter_4A_plots/asset_calibration.json`

---

## 1. Executive Summary

Итерация `4A` выполнена в полном объёме и **не изменила ни одного файла
`src/dsp/`, `src/processor/`, `src/ui/`, `src/cli/`**. Все рабочие спрайты
пересобраны из `user/assets/` числовым CV-пайплайном, лицевая панель
отрисована в масштабе 100 % на логическом холсте `960×720`, а `assets/layout.json`
зафиксировал нормированные и абсолютные координаты всех 9 CORE-контролов,
2 LED и Top System Bar.

| Гейт 4A | Статус | Ключевой результат |
| :--- | :---: | :--- |
| Row/column alignment (layout) | **PASS** | `0.00 px`; отклонение от запечённых гнёзд `≤ 3.344 px` |
| Knob rotational wobble | **PASS** | white `0.323 px`, black `0.580 px` (лимит `1.0`) |
| Switch nut drift | **PASS** | `0.000 px` (лимит `0.5`), `sw_up` — строгий mirror `sw_down` |
| Hitbox / label collisions | **PASS** | `0` и `0` |
| Top System Bar fit | **PASS** | `960 px`, 0 наложений, preset `208 px ≥ 170` |
| LED glow bounds | **PASS** | `bounds = 3.0·r_lens`, alpha на границе `= 0` |
| Assets budget | **PASS** | `2.959 MB ≤ 3.5 MB` (бинарные спрайты; `layout.json` +17.5 KB) |
| Face-panel mockup | **PASS** | mockup + grid + calibration sheet + collage |
| Боевой C++ UI | **N/A** | фаза A, код не трогался |

**Ключевые находки:**
1. `bg_gk_v2.png` — **полностью непрозрачный** корпус (модальная alpha `253`,
   `54.9 %` всех пикселей; max `255`) с **запечёнными чёрными гнёздами** под
   все контролы: 5 крутилок `r_eq ≈ 37.0–37.9`, рычажок `31.96`, галетник
   `32.65`, футсвичи `54.5`, LED-посадочные места `21.6–21.7`.
2. `full_pedal_gk.png` и `bg_gk_v2.png` — **два разных арт-прохода**:
   `28.89 %` пикселей отличаются `> 24/255` (`18.62 %` `> 64`, `13.75 %` `> 128`).
   Поэтому координаты взяты по гнёздам **отгружаемой платы**, а не по рендеру.
3. Плата **не содержит цветных LED-линз** — только чёрные посадочные места;
   в `full_pedal_gk` линзы янтарные (peak `[255,253,221]`, средний `[253,242,40]`).
   Значит, LED обязан рисовать UI, а не арт.
4. Центральный ряд концепта **асимметричен**: `INSTINCT x=241.86`,
   `ORDER x=930.39`, середина `586.12` против оси корпуса `608.44` —
   **`22.32 px` влево**. Это запечено в плату; вынесено в вопросы Архитектору.
5. Ряд 5 крутилок — **строго одна линия** (`y` spread `0.288 px`), не дуга.

---

## 2. Архитектурные и технические решения

### 2.1. Пайплайн калибровки (`calibrate_assets.py`)

Скрипт идемпотентен, детерминирован (RANSAC с фиксированным seed) и читает
**только** `user/assets/`. Выход — 9 файлов в `assets/` + `layout.json`.

| Шаг | Алгоритм | Выход |
| :--- | :--- | :--- |
| Backdrop | LANCZOS `1944×1458 → 1440×1080`, мягкая виньетка `−20 %` к углам, JPEG q89 | `backdrop_4x3.jpg` |
| Body | alpha `253 → 255` (модальная непрозрачность), tight silhouette bbox `[150,26,915,1151]`, прозрачный pad `16 px`, LANCZOS до `1160 px` | `pedal_body.png` `929×1160` |
| White knob | RANSAC внешнего тела, **отсечение запечённой тени** (alpha-ramp на `r+1`), кроп по оптическому центру, `512×512` | `knob_white.png` |
| Black knob | RANSAC тела, кроп по оптическому центру, `512×512` | `knob_black.png` |
| Switch | RANSAC безеля `sw_center`/`sw_down`, **единый** source→output scale, affine с гайкой в `(128,128)`, highlight cap `>240→228`, blur `0.35`, `sw_up` = vertical flip `sw_down` | `sw_center/down/up.png` |
| Footswitch | RANSAC base/button, единый scale, центры в `(128,128)` | `fs_base.png`, `fs_button.png` |
| Layout | классификация гнёзд по площади/позиции, точная симметрия строк, `layout.json` | контракт 4B |

### 2.2. Геометрия и координаты

- **Окно:** логически `960×720` (4:3), фиксировано; Top Bar `46 px`;
  корпус `509.123×636.0 px` в rect `[225.439, 65.0, 509.123, 636.0]`,
  масштаб source→canvas `0.537616`.
- **Нормировка:** `norm = (x − crop_x)/crop_w`, где
  `crop_bbox = [134, 10, 947, 1183]` (tight bbox + pad 16).
- **Ряд крутилок:** ось `x = 608.443`, шаг `172.642`, `y = 374.786`.
  Позиции: `263.158 / 435.801 / 608.443 / 781.085 / 953.728` (source).
- **Средний ряд:** `y = 687.709`; `INSTINCT (241.86, 687.19)`,
  `ORDER (930.39, 688.23)`; середина `586.123` (арт-асимметрия `22.32 px`).
- **Футсвичи:** `y = 1020.081`, полушаг `300.402` (`307.77 / 908.57`).
- **LED:** `y = 905.434`, полушаг `297.307`; на канве `r_lens = 13.978 px`,
  `glow = 41.934 px` (`3.0·r_lens`).
- **Размеры на канве:** white knob `Ø60.04` (`sprite 66.71`), ORDER `Ø75.15`
  (`sprite 83.50`), INSTINCT `безeль Ø45.82` (`sprite 75.19`),
  footswitch base `Ø74.49` (`sprite 82.19`), button ratio `0.5393`.

### 2.3. Top System Bar (15 элементов, `960×46`)

| Элемент | x | y | w | h | Примечание |
| :--- | ---: | ---: | ---: | ---: | :--- |
| logo | 10 | 6 | 160 | 34 | `FEDOROV` + `GLITCH KNIGHT`, клик → About |
| undo / redo | 178 / 204 | 10 | 24 / 24 | 26 | `juce::UndoManager` |
| A > B | 236 | 10 | 34 | 26 | swap `ValueTree` |
| prev | 328 | 10 | 20 | 26 | `<` |
| preset | 352 | 8 | **208** | 30 | `≥ 170 px`; `*` в `16 px` от стрелки |
| next | 564 | 10 | 20 | 26 | `>` |
| save | 594 | 10 | 28 | 26 | floppy; `Shift+Click = Save As` |
| advanced | 630 | 8 | 80 | 30 | хук 5B, в 4B неактивен |
| mix label / knob / lock | 748 / 774 / 806 | — | 26 / 28 / 24 | — | `SYS_MIX` + `SYS_MIX_LOCK` |
| out label / knob | 840 / 866 | — | 26 / 28 | — | `SYS_OUTPUT` |
| menu | 930 | 10 | 24 | 26 | `...` |

Правый край `954 px ≤ 960`, наложений нет, все подписи проходят fit-check
(шрифт автоматически уменьшается до влезания).

### 2.4. Типографика и палитра

- **Рекомендация 4B:** встроить **EB Garamond** (OFL) —
  `EBGaramond12-Regular.ttf` + `EBGaramond12-Bold.ttf` (в системе есть,
  `514 288 B` + `58 416 B`). `Cinzel` в WSL2 **отсутствует**; при желании
  добавить как display-лицо (OFL) отдельным сабсетом. Для экономии бюджета
  использовать `pyftsubset` (Latin + пунктуация, ~80–120 KB).
- **Палитра:** parchment `#E8DCC4`, obsidian `#121418`, cinnabar `#B8322A`,
  gold `#C9A24B`, steel `#6E7478`, LED ENGAGE `#39E0C8`, LED SIEGE `#E8A33A`.

### 2.5. RFC для боевого UI `4B`

| Класс | Контракт |
| :--- | :--- |
| `SpriteMipCache` | уровни `64/96/128/160/192/256 px`, прогрессивный половинный downscale; выбор по `getPhysicalPixelScaleFactor()`; `triggerAsyncUpdate()`, rebuild **вне** `paint()`; источник — те же `assets/*.png`. |
| `MedievalLookAndFeel` | EB Garamond, палитра, круглые spotlight-вырезы (`addEllipse`, even-odd), non-opaque `TooltipWindow`. |
| `CalibratedKnob` | статичная тень + поворот спрайта вокруг `(w/2,h/2)`; optical centre уже в центре; double-click reset; readout; `ORDER` — 5 детентов `I..V` с шагом `36°`; `DISCORD` — контекстный readout. |
| `ToggleSwitch3Way` | `sw_center/down/up`, hit-test по безелю; позиции `CONSTANT/TAIL/STRIKE`. |
| `FootswitchButton` | `fs_base` + `fs_button`; press: `scale 0.93`, `dy +1.5 px`, `dim 0.88`; `ENGAGE` latch, `SIEGE` momentary/latch. |
| `GlowLed` | `bounds = 3.0·r_lens`, `hitTest = r_lens`; ON: core + halo `2.2–3.0·r`, alpha `≤0.22`, `alpha=0` на границе; OFF: тёмная линза без цветной наклейки. |
| `TopSystemBar` | 15 элементов из `layout.json`; `*` в `paintOverChildren` с offset `16 px`. |
| `AboutOverlay` | клик по логотипу; non-opaque карточка. |
| `GlitchKnightProcessor` | `juce::UndoManager`; A/B слоты (`ValueTree` swap); `SYS_MIX_LOCK` вне APVTS; `PropertiesFile` для `SYS_UI_SCALE` (`85/100/115/130/150`) и `SYS_TOOLTIPS`; 6 factory-пресетов по сценариям манифеста; `.gkpreset`/`.xml`. |

**`CORE_DISCORD` readout:** хранить один APVTS-параметр `0..1` и мапить в
контекстные единицы в UI-слое: `−12 st … +12 st` (SCREAM),
`Ring/FS` (CYBER), `ms` (SHARD), `E1…E4` (FORGE), `cents` (VEIL).
Per-mode память последнего значения — **только UI-слой** (словарь
`mode → float`), без второго APVTS-параметра; при смене `CORE_ORDER` UI
восстанавливает ручку, DAW-автоматизация остаётся на едином ID.

---

## 3. Инспекция и метрики (точные числа)

### 3.1. CV-находки по исходникам

| Метрика | Значение |
| :--- | ---: |
| `full_pedal_gk` vs `bg_gk_v2`, diff `>24/255` | **28.89 %** |
| diff `>64` / `>128` | `18.62 %` / `13.75 %` |
| средняя разница RGB | `41.28` |
| `bg_gk_v2` модальная alpha `253` | `54.94 %` всех пикселей |
| `bg_gk_v2` alpha max | `255` |
| корреляция полосы под крутилками (plate vs concept) | **`−0.046`** |
| корреляция контрольной полосы без контролов | `0.267` |
| тёмная фракция под крутилками: concept / plate | `0.31–0.35` / `0.07–0.11` |

**Вывод:** контрольные зоны перерисованы между проходами. Плата несёт
запечённые гнёзда, но не гарантирует финальные подписи; в 4B текст рисовать
UI-слоем с тенью/подложкой и проверить отсутствие дублей.

### 3.2. Запечённые гнёзда (anchor-точки)

| Контрол | `cx` | `cy` | `r_eq` | `fill` |
| :--- | ---: | ---: | ---: | ---: |
| WRATH | 263.750 | 374.653 | 37.910 | 0.782 |
| DISCORD | 439.145 | 374.749 | 37.159 | 0.782 |
| CLEAVE | 610.918 | 374.942 | 37.198 | 0.783 |
| DECAY | 782.091 | 374.782 | 36.936 | 0.783 |
| PURGE | 954.319 | 374.804 | 37.082 | 0.778 |
| INSTINCT | 241.860 | 687.189 | 31.960 | 0.783 |
| ORDER | 930.386 | 688.228 | 32.645 | 0.780 |
| ENGAGE FS | 307.769 | 1020.126 | 54.540 | 0.787 |
| SIEGE FS | 908.574 | 1020.036 | 54.476 | 0.785 |
| ENGAGE LED | 309.806 | 905.452 | 21.602 | 0.775 |
| SIEGE LED | 904.421 | 905.417 | 21.749 | 0.768 |

### 3.3. Калибровка спрайтов

| Спрайт | Source | Optical centre | Radius src | Crop src | Out | Bytes |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: |
| `knob_white` | `1984×2118` | `(992.976, 1047.223)` | `716.686` | `1593` | `512²`, body `Ø460.8` | `202 823` |
| `knob_black` | `2048×2048` | `(1025.333, 1023.194)` | `806.955` | `1793` | `512²`, body `Ø460.8` | `319 915` |
| `sw_center` | `580²` | nut `(296.58, 298.44)` | bezel `260.58` | shared scale `0.30092` | `256²` | `55 453` |
| `sw_down` | `869²` | nut `(440.61, 421.80)` | bezel `257.82` | — | `256²` | `60 425` |
| `sw_up` | mirror `sw_down` | `(128,128)` | — | — | `256²` | `60 298` |
| `fs_base` | `1105²` | `(564.253, 556.682)` | `483.97` | scale `0.23968` | `256²`, base `r=116` | `105 620` |
| `fs_button` | `645²` | `(316.890, 328.637)` | `261.01` | — | `256²`, button `r=62.56` | `39 894` |
| `backdrop_4x3` | `1944×1458` | — | — | — | `1440×1080` q89 | `346 675` |
| `pedal_body` | `1214×1296` | — | — | `947×1183` incl. pad | `929×1160` | `1 911 998` |

**Rotational wobble (0/90/180/270°, 512²):**

| Спрайт | Centroid drift | Radius spread | Статус |
| :--- | ---: | ---: | :---: |
| `knob_white` | **0.323 px** | `0.000 px` | PASS |
| `knob_black` | **0.580 px** | `0.000 px` | PASS |

**Switch nut drift (256²):** `0.000 px`; безель `r_out = 77.37 / 77.40 / 77.20`.
**Footswitch:** base `r_out=116.0`, button `r_out=62.56`, ratio `0.5393`,
press `{scale 0.93, dy 1.5, dim 0.88}`.

### 3.4. Выравнивание и коллизии

| Метрика | Значение | Статус |
| :--- | ---: | :---: |
| Knob row `y` spread (source) | `0.288 px` | одна линия |
| Knob row layout symmetry error | `0.00 px` | PASS |
| Knob row anchor deviation (vs гнёзда) | `3.344 px` | frogiven |
| Footswitch symmetry error | `0.00 px` | PASS |
| Footswitch anchor deviation | `0.272 px` | PASS |
| Middle-row art asymmetry | **`22.32 px`** | вопрос Архитектору |
| Hitbox collisions | `0` | PASS |
| Label collisions | `0` | PASS |
| LED `alpha` на `3.0·r_lens` | `0` | PASS |

### 3.5. Бюджет ассетов

| Файл | Размер |
| :--- | ---: |
| `pedal_body.png` | `1.823 MB` |
| `knob_black.png` | `0.305 MB` |
| `backdrop_4x3.jpg` | `0.331 MB` |
| `knob_white.png` | `0.193 MB` |
| `fs_base.png` | `0.101 MB` |
| `sw_down.png` | `0.058 MB` |
| `sw_up.png` | `0.058 MB` |
| `sw_center.png` | `0.053 MB` |
| `fs_button.png` | `0.038 MB` |
| `layout.json` (text contract, вне бюджета спрайтов) | `0.017 MB` |
| **Бинарные ассеты** | **`2.959 MB`** (`≤ 3.5`) |

### 3.6. Артефакты

| Артефакт | Путь |
| :--- | :--- |
| Mockup 100 % | `docs/reports/iter_4A_plots/front_panel_mockup_100.png` |
| Grid overlay | `docs/reports/iter_4A_plots/front_panel_grid_overlay.png` |
| Calibration sheet | `docs/reports/iter_4A_plots/asset_calibration_sheet.png` |
| Collage | `docs/reports/iter_4A_plots/visual_summary_collage.png` |
| Metrics JSON | `docs/reports/iter_4A_plots/ui_rfc_4a_metrics.json` |
| Calibration JSON | `docs/reports/iter_4A_plots/asset_calibration.json` |
| Layout contract | `assets/layout.json` |

---

## 4. Проблемы, аномалии и Edge Cases

1. **Плата и концепт — разные арт-проходы.** `28.89 %` пикселей `>24/255`.
   Координаты взяты по запечённым гнёздам `bg_gk_v2` (отгружаемая плата),
   концепт `full_pedal_gk` — только для CV-перекрёстной проверки. Иначе
   спрайты не закрывали бы гнёзда.
2. **Запечённая тень `knob_white`.** Source имеет тень `(−18.5, +66) px`;
   она отсечена alpha-ramp по внешнему радиусу (RANSAC `r=716.686`), маркер
   не задет. Wobble `0.323 px` подтверждает чистый оптический центр.
3. **`knob_black` wobble `0.580 px`** — выше белой (0.323), но в лимите
   `1.0 px`. Причина — асимметричные блики на чёрном пластике; на экране
   это `< 0.09 px` при 100 %.
4. **`sw_down` и `sw_up` не зеркальны в исходниках** (Y-центроиды
   `449.7 / 418.3`, X `+8.9 px`). Решение Playbook §5.3: калибруем
   `sw_center` + `sw_down`, `sw_up` получаем строгим vertical flip —
   nut drift `0.000 px`.
5. **Асимметрия среднего ряда.** `INSTINCT`/`ORDER` запечены на `22.32 px`
   левее оси корпуса. Симметричные координаты сломали бы закрытие гнёзд.
   В `layout.json` зафиксированы арт-точки; вариант `symmetric` вынесен
   в вопросы (см. §5).
6. **Подписи на плате.** Полоса под крутилками коррелирует с концептом
   всего `−0.046` (контрольная полоса `0.267`), тёмная фракция
   `0.07–0.11` против `0.31–0.35`. Плата не гарантирует финальный текст;
   в 4B рисовать подписи UI-слоем и проверять дубли.
7. **LED-линзы отсутствуют в плате.** Есть только чёрные посадочные места
   `r≈21.7`; янтарные линзы есть только в концепте. UI обязан рисовать
   линзу и свечение; `GlowLed` уже проверен на `alpha=0` на `3·r_lens`.
8. **Шрифты.** `Cinzel` в WSL2 нет; `EB Garamond` есть (OFL). Полные TTF
   (`514 KB + 58 KB`) выведут бюджет за `3.5 MB`, поэтому в 4B — сабсет
   `pyftsubset` (~80–120 KB) или использовать только Bold + synthetic SC.
9. **Точность anchor-отклонения `3.344 px`.** Следствие принудительно
   равного шага `172.642 px` при неидеально равных гнёздах (175.4 / 171.8 /
   171.2 / 172.2). Спрайт `Ø60` полностью закрывает гнездо `Ø74` при
   смещении `<4 px`; на мокапе `frac_black < 0.3 %`.

---

## 5. Статус `TODO.md` и вопросы к Архитектору / Заказчику

### Статус
- `4A` закрыта: 9/9 числовых гейтов PASS, 0 изменений боевого C++.
- `assets/` содержит все 9 откалиброванных спрайтов + `layout.json`.
- `TODO.md` обновлён: 4A отмечена, для 4B добавлен точный чеклист.

### Вопросы к Архитектору перед 4B
1. **Средний ряд:** принимаем арт-асимметрию `22.32 px` (контролы стоят на
   запечённых гнёздах) или в 4B **чистим плату** (inpaint гнёзд) ради
   точной симметрии `INSTINCT`/`ORDER`?
2. **Подписи:** плата может уже содержать живописный текст под крутилками.
   Рисуем подписи поверх с legibility-подложкой или сначала делаем
   отдельный чистый «label-free» проход платы?
3. **LED-цвета:** `ENGAGE = #39E0C8` (бирюза), `SIEGE = #E8A33A` (янтарь) —
   утверждаем? Или оба янтарные, как в концепте?
4. **ORDER-детенты:** шаг `36°`, позиция `I` = указатель вверх (`0°`)?
   На мокапе показан `II` (`−36°`).
5. **Пресеты:** 6 factory-пресетов строго по 6 сценариям манифеста —
   подтверждаем имена/порядок?
6. **Шрифт:** `EB Garamond` сабсет (Regular+Bold) — ок, или нужен `Cinzel`
   для логотипа (добавит ~100–150 KB)?

### Следующий шаг
`4B`: `SpriteMipCache`, `MedievalLookAndFeel`, `CalibratedKnob`,
`ToggleSwitch3Way`, `FootswitchButton`, `GlowLed`, `TopSystemBar`,
фиксация окна `960×720`, `UndoManager`/A-B/Mix Lock, 6 пресетов,
UI Pixel Audit и повторная Windows-сборка.

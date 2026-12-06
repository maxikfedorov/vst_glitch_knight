# HOTFIX REPORT — `INSTINCT`: восстановление яркости и гарантированный рендер гайки `sw_base`

**Проект:** Glitch Knight by FEDOROV
**Итерация:** `toggle-fix` (hotfix поверх `f8d80b2`)
**Дата:** 2026-12-06
**Платформы:** Linux native (`gk_ui_snapshot`, `gk_cli`) + Windows x64 (MinGW-w64 posix)
**Статус:** **PASS** (13/13 гейтов)

---

## 1. Executive Summary

Найдены и устранены две причины дефекта `INSTINCT`:

1. **Потемнение `sw_base` на всех платформах.** В `ToggleSwitch3Way::paint()`
   слой статичной тени выставлял кисть `black.withAlpha(0.24f)`, а сразу за
   ним `sw_base` рисовался через `drawImage` **без сброса кисти**. JUCE
   software renderer умножает альфу изображения на альфу текущей кисти
   (`juce_RenderingHelpers.h:2377 — auto alpha = fillType.colour.getAlpha();`).
   В результате гайка рисовалась на ~24 % поверх тёмного корпуса; измеренное
   отношение яркостей было **0.577**.
2. **Полное «исчезновение» гайки в Windows VST3 / Ableton Live.** Тот же
   механизм: 24 %-я гайка поверх тёмного запечённого гнезда корпуса сливалась
   с ним. Рычаг рисовался после `setColour(white)` и оставался ярким — поэтому
   в Ableton был виден только рычаг. `BinaryData::sw_base_png` присутствовал
   в сборке; ассет и `SpriteMipCache` были исправны.

Исправление: каждый слой обёрнут в `juce::Graphics::ScopedSaveState`, перед
`sw_base` и перед каждым рычагом явно выставляются
`setColour(Colours::white)` + `setOpacity(1.0f)`. Живая тень сужена, её
суммарная source-over плотность ограничена `≤ 0.32`. В `SpriteMipCache`
добавлен синхронный fallback `getSource()` и `jassert`, а `get()` больше
никогда не возвращает пустой `Image` при непустом entry.

| Гейт | Статус | Факт |
| :--- | :---: | :--- |
| `sprite_extraction` | **PASS** | 4/4 спрайта, `holes=0`, без relight |
| `pivot_alignment` | **PASS** | max error `0.877 px` |
| `motion_continuity` | **PASS** | 5 уникальных кадров, drift `0.0` |
| `base_luma_preservation` | **PASS** | ratio `0.980–1.005`, RGB delta `5.39–8.46` |
| `base_presence_first_frame_all_scales` | **PASS** | 20/20, nut luma `117.5–119.0`, Δhole `69.5+` |
| `assets_budget` | **PASS** | `4 378 359 B = 4.176 MB` |
| `utf8_source_audit` | **PASS** | 0 нарушений |
| `undo_transactions` | **PASS** | один жест |
| `dsp_smoke` | **PASS** | Null `0.0`, Silence `−200 dBFS` |
| `cpu_benchmark` | **PASS** | RTF @ 96 kHz `< 0.025` |
| `windows_binary` | **PASS** | 0 MinGW DLL, 3 экспорта, `.rsrc` |
| `deployed_build` | **PASS** | MD5 установленного VST3 совпал |
| `release_artifacts` | **PASS** | Setup + Portable + `sha256sum -c` |

---

## 2. Первопричины (файл, строка, механизм)

### 2.1 Утечка альфы кисти в Слой 1

- `src/ui/toggle_switch_3way.cpp` (коммит `f8d80b2`), строки **178–187**:
  ```cpp
  // Layer 0: static nut shadow on the pedal body.
  {
      const float r = 80.0f;
      g.setColour (juce::Colours::black.withAlpha (0.24f));
      g.fillEllipse (...);
  }
  // Layer 1: metal base
  g.drawImage (base, juce::Rectangle<float> (0.0f, 0.0f, kCanvas, kCanvas));
  ```
  Кисть после тени — чёрная с альфой `0.24`.
- `external/JUCE/modules/juce_graphics/native/juce_RenderingHelpers.h`, строка
  **2377**:
  ```cpp
  auto alpha = fillType.colour.getAlpha();
  ```
  `renderImage()` умножает **альфу каждого пикселя изображения** на альфу
  текущей кисти (`0…255`). `Graphics::setOpacity()` — отдельный механизм,
  он ни при чём.
- Итог: `sw_base` рисовался в 24 %-й непрозрачности. На Linux поверх
  синего корпуса это дало `rendered/source = 0.577`, на тёмном гнезде
  Windows — практически полное слияние с фоном.

### 2.2 Почему в Ableton пропала именно гайка, а рычаг остался

- Рычаг рисуется в Слое 3 **после** `g.setColour(juce::Colours::white)`
  в Слое 2, поэтому его альфа была 255.
- Гайка рисуется в Слое 1 **до** этого сброса, поэтому наследовала
  `0.24` от статичной тени.
- `BinaryData::sw_base_png` и `SpriteMipCache::loadAll()` исправны:
  `loadAll()` вызывается синхронно в конструкторе редактора
  (`src/processor/plugin_editor.cpp:78`), уровни 64…256 строятся сразу.
  Пропажи ассета не было; это был тот же alpha-leak, усиленный тёмным
  фоном Ableton.

### 2.3 Дополнительная защита от «пустого» первого кадра

- `SpriteMipCache::get()` теперь возвращает `entry.source`, если лестница
  мипов пуста, вместо `juce::Image{}`
  (`src/ui/sprite_mip_cache.cpp:81–83`).
- Добавлен `SpriteMipCache::getSource()` — синхронный fallback
  (`sprite_mip_cache.cpp:94–98`).
- В `ToggleSwitch3Way::paint()`:
  `if (!base.isValid()) base = mips.getSource("sw_base.png");`
  и `jassert(base.isValid())`; то же для рычагов.
- Все слои обёрнуты в `ScopedSaveState`, перед гайкой и рычагом явно:
  `g.setColour(Colours::white); g.setOpacity(1.0f);`.

### 2.4 Живая тень

- Радиусы оставлены узкими (`rx 6–9`, `ry 3.5–6.5` design px).
- Веса слоёв изменены с `0.52 / 0.16` на `0.45 / 0.12`; суммарная
  source-over плотность при максимальном `alpha = 0.42` не превышает
  **`~0.31`**, поэтому хром вокруг рычага сохраняет 100 % яркости.
- После тени кисть принудительно возвращается в белую.

---

## 3. Метрики до/после

### 3.1 `base_luma_preservation` (кольцо `r ∈ [36,70]`, источник `assets/sw_base.png`)

| Кадр | ratio до | RGB delta до | ratio после | RGB delta после |
| :--- | ---: | ---: | ---: | ---: |
| `baseonly` (anim `0`) | `0.5768` | `55.92` | **`0.9996`** | **`5.39`** |
| `anim -1.00` (видимый, левое кольцо) | — | — | `0.9800` | `8.46` |
| `anim 0.00` (видимый, левое кольцо) | — | — | `0.9966` | `5.63` |
| `anim +1.00` (видимый, левое кольцо) | — | — | `1.0049` | `8.08` |

Коридор гейта: ratio `[0.92, 1.05]`, RGB delta `< 12`.

### 3.2 `base_presence_first_frame_all_scales`

Свежий редактор на каждый UI-масштаб; первый снимок — буквально первый
`paint()`. 5 масштабов × 4 физических = **20/20**.

| UI scale | physical | crop | nut luma | hole luma | Δhole | Δbody |
| ---: | ---: | :---: | ---: | ---: | ---: | ---: |
| 85 % | 1.00 | `60×60` | `118.23` | `47.02` | `71.21` | `113.31` |
| 85 % | 2.00 | `120×120` | `118.18` | `46.21` | `71.97` | `113.09` |
| 100 % | 1.00 | `70×70` | `119.01` | `49.54` | `69.47` | `113.97` |
| 100 % | 2.00 | `140×140` | `118.01` | `46.76` | `71.25` | `113.25` |
| 115 % | 1.50 | `122×122` | `117.46` | `46.54` | `70.92` | `112.36` |
| 125 % | 2.00 | `176×176` | `118.19` | `45.86` | `72.33` | `113.44` |
| 150 % | 2.00 | `212×212` | `118.18` | `45.88` | `72.30` | `113.43` |

Минимумы: `nut_luma = 117.46` (лимит `105`), `Δhole = 69.47` (лимит `65`),
`Δbody = 112.36` (лимит `25`). Ни один DPI/UI-scale не даёт пустую гайку.

### 3.3 Прочее

| Метрика | Значение |
| :--- | ---: |
| `assets/` | `4 378 359 B = 4.176 MB` |
| Null / Silence | `0.0` / `−200.0 dBFS` |
| Motion centroids | `49.01 → 71.07 → 106.88 → 142.91 → 160.30` |
| Base ring drift | `0.0 px` |

### 3.4 Коллаж

`docs/reports/iter_toggle_plots/toggle_motion_collage.png` пересобран:
добавлена прямая пара **`source sw_base.png` ↔ `rendered base`** с подписью
измеренного `ratio`, рядом с 4 спрайтами и 5 фазами движения.

---

## 4. Windows и деплой

- Чистая пересборка `build_win/` (`clean` + `GlitchKnightAssets`, `gk_ui`,
  `GlitchKnight_VST3`, `GlitchKnight_Standalone`).
- `objdump -p`: **0** `libstdc++` / `libgcc` / `libwinpthread` DLL,
  **3** экспорта (`GetPluginFactory`, `InitDll`, `ExitDll`), `.rsrc` на месте.
- `BinaryData::sw_base_png` проверен в собранном бандле (`strings`).
- System-deploy в `C:\Program Files\Common Files\VST3\GlitchKnight.vst3`
  при закрытом Ableton; MD5 источника и цели совпал.
- VST3: `798b8390fc929d2e8d61e15348c5da7a`, размер `12 818 983 B`.
- Standalone: `13 143 640 B`.
- `dist/`: Setup `8 488 871 B` (`c4b16ec3626494771313d6ad62625b7313065cf98233abd0b88fe66964ac2003`),
  Portable `15 815 031 B` (`2fad8573c4314360c26da19287bbac212708bfd73ba05c90f722142b03fd260f`),
  `sha256sum -c` PASS.
- `docs/images/ui_front_panel.webp` пересобран после фикса.

---

## 5. Статус и вопросы

- Тег `v1.1.0` **не пересоздавался**, `v1.1.1` **не ставился** — до
  визуальной приёмки Заказчиком в Ableton Live.
- Коммит: `fix(ui): restore full brightness and guaranteed rendering of
  toggle base nut`.
- Отчёт: `docs/reports/iter_toggle_fix_report.md`.
- Вопрос: после подтверждения в Ableton — публиковать артефакты в
  существующий Release `v1.1.0` или выпускать `v1.1.1`?

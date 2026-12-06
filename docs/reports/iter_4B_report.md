# ITERATION 4B REPORT — Боевая реализация лицевого UI, Top System Bar и Windows VST3

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `4B` (Phase B; боевой C++ UI и обвязка процессора)
**Дата:** 2026-12-06
**База:** `4A` / `4A-rev2` (`2a25aab`)
**Платформы:** Linux native (`gk_ui_snapshot`, `gk_cli`) + Windows x64 (VST3 / Standalone, MinGW-w64 posix)

---

## 1. Executive Summary

Боевой лицевой UI педали реализован с нуля по контракту `assets/layout.json`:
`SpriteMipCache`, `MedievalLookAndFeel` с вшитым EB Garamond, 5 белых крутилок,
5-позиционный ORDER, 3-позиционный INSTINCT, 2 футсвича с физической
анимацией, 2 LED, полный Top System Bar (включая IN/OUT метры), About,
Undo/Redo, A/B, Mix Lock, 6 заводских пресетов и `PropertiesFile`.
DSP-математика `src/dsp/` не менялась; добавлен только проброс уже
существующих lock-free атомиков пиков в редактор.

| Гейт 4B | Статус | Факт |
| :--- | :---: | :--- |
| `snapshot_sizes` | **PASS** | 960×720 / 960×720 / 960×720 / 816×612 / 1440×1080 |
| `led_halo` | **PASS** | Δ на `2.85·r_lens` = `0.20`; `3.0·r` = `0.00`; CV кольца `0.005`; углы `0.0` |
| `state_differences` | **PASS** | ORDER `1426 px`, SIEGE `1610 px`, `*` `16 px`, A\|B `209 px`, Lock `212 px` |
| `top_bar_dark_meters` | **PASS** | средняя яркость `28.44`; cream `0.0 %`; цветных px метра `512`; контраст текста ×`5.21` |
| `about_overlay` | **PASS** | текст `1878 px`; золото `215 px`; общая яркость `0.367` от default |
| `layout_scaling_drift` | **PASS** | max drift `1.372 / 0.811 / 0.794 px` (100 / 85 / 150 %) |
| `dsp_regression` | **PASS** | Null `0.0`, Silence `−200 dBFS`, Phase comb `0.003 dB`, RTF `0.02031` @ 96 kHz |
| Assets budget | **PASS** | **`3.128 MB`** ≤ `3.5 MB` (включая сабсеты шрифтов) |

**Итого: 7/7 гейтов PASS, 14/14 DSP-гейтов `3C` не затронуты.**
Бинарники: VST3 `11 584 473 B`, Standalone `11 537 418 B`, 0 MinGW DLL,
3 экспорта, MD5 `0b1534da84495bfd18061c44032d2612`.

---

## 2. Архитектура UI и состояния

### 2.1 Карта модулей

| Файл | Роль |
| :--- | :--- |
| `src/ui/ui_theme.*` | Палитра `4A-rev2`, встроенные Typeface, парсер `#RRGGBB` |
| `src/ui/ui_drawing.*` | Направленная тень и изотропное радиальное гало |
| `src/ui/layout_data.*` | Типизированный разбор вшитого `layout.json` через `juce::JSON` |
| `src/ui/sprite_mip_cache.*` | Прогрессивный мип-кэш `64…512 px`, async-перестройка |
| `src/ui/medieval_look_and_feel.*` | EB Garamond, кнопки, ComboBox, PopupMenu, тултипы, мини-слайдеры |
| `src/ui/calibrated_knob.*` | 5 белых ручек: спрайт, тень, readout, контекстные единицы |
| `src/ui/order_rotary_switch.*` | Чёрный галетник, 5 точных углов, доворот 60 ms |
| `src/ui/toggle_switch_3way.*` | `sw_up / sw_center / sw_down` |
| `src/ui/footswitch_button.*` | `fs_base` + `fs_button`, press/release 55/90 ms |
| `src/ui/glow_led.*` | Линза + гало `3·r_lens`, `hitTest = r_lens` |
| `src/ui/top_system_bar.*` | 15 элементов, метры, меню, `*`, About-хук |
| `src/ui/about_overlay.*` | Полупрозрачная карточка v0.4.0 / GPLv3 |
| `src/processor/preset_manager.*` | 7 заводских пресетов + `.gkpreset`, dirty-флаг |
| `src/processor/plugin_editor.*` | Сборка сцены, масштабы, таймер 60 Hz, snapshot-хуки |
| `src/processor/plugin_processor.*` | UndoManager, A/B, Mix Lock, `PropertiesFile`, метры |

### 2.2 Координатный контракт

Все координаты берутся из `assets/layout.json` (canvas `960×720`).
Корпус: `[235.045, 84.0, 489.91, 612.0]`, верхний зазор `36 px`.
Компоненты размещаются как `(layout · scale)`; `designScale = width / 960`.
В `paint()` не осталось ни одного «магического» числа, кроме радиусов,
заданных контрактом (`sprite_fraction`, `button_cover`, `glow_radius_factor`).

### 2.3 SpriteMipCache и HiDPI

Источники декодируются один раз из `BinaryData`; для каждого спрайта
строится лестница `64 / 96 / 128 / 160 / 192 / 256 / 384 / 512 px`.
Уровень выбирается как `targetPx · getPhysicalPixelScaleFactor()`, поэтому
на 2×/3× мониторах спрайт блитится близко к 1:1 без муара. Перестройка
уровней идёт через `triggerAsyncUpdate()` и никогда внутри `paint()`.

### 2.4 ORDER: углы запечённых цифр

| Индекс | Позиция | Угол (12h = 0, CW) |
| ---: | :--- | ---: |
| 0 | `I. SCREAM` | `−1.82°` |
| 1 | `II. CYBER` | `−61.02°` |
| 2 | `III. SHARD` | `+61.61°` |
| 3 | `IV. FORGE` | `−120.29°` |
| 4 | `V. VEIL` | `+123.87°` |

Клик по сектору выбирает ближайшую цифру, вертикальный драг/колесо идут
последовательно `0→1→2→3→4`, доворот анимируется smoothstep за `60 ms`.
Проверка по пикселям: белая риска при `IV` легла на **`237.8°`** при
эталонных `239.71°` (разница — тонкая антиалиасная риска).

### 2.5 Футсвичи и LED

`ENGAGE` — latch; `SIEGE` — momentary, но при `ADV_SIEGE_LATCH == true`
работает как latch. Анимация: `55 ms` вниз / `90 ms` вверх @ 60 FPS,
`scale 1.00→0.91`, `dy 0→+2.2 px`, `brightness 1.00→0.86`, тень сжимается
(`r 8→3 px`, α `0.30→0.18`, offset `(2,5)→(1,2)`).
LED: `bounds = 3·r_lens`, `hitTest = r_lens`, OFF — тёмное стекло, ON —
ядро + изотропное гало amber `#F2B544` / ruby `#E6422E`, alpha `0` на
`0.95` радиуса.

### 2.6 Top System Bar

`960×48`, 5 групп с разделителями, высота контролов `28 px`, радиус `3 px`,
фон `#171512 → #100E0C`, золотая линия `1 px`. Реализованы: бренд/About,
Undo/Redo (глифы Volante `icon_undo/redo.png`), `A|B`, `< Preset * >`,
Save (векторная дискета, Shift = Save As), `ADVANCED` (чистая кнопка-хук 5B),
`MIX` + мини-крутилка + Lock, `OUT` + мини-крутилка, двойной IN/OUT метр
(`76×28`, два ряда по `6 px`, риски `−24/−12/−6/0 dB`, бронза→золото→киноварь,
peak-hold `2 px` с падением `0.35 dB/tick`), меню `...`.
Звёздочка `*` рисуется в `paintOverChildren` в `27 px` от правого края
(≈`16 px` от шеврона).

### 2.7 Процессор: Undo, A/B, пресеты, настройки

- `juce::UndoManager` передан в `APVTS`; жест ручки = одна транзакция.
- A/B: два `ValueTree`-слота; swap сохраняет текущий слот и грузит другой;
  Copy A→B / B→A в меню `...`.
- `SYS_MIX_LOCK` живёт вне APVTS (`bool` + `ValueTree` плагина); при
  включённом замке загрузка пресета и A/B восстанавливают `SYS_MIX`.
- 7 заводских пресетов (Init + 6 сценариев манифеста) + пользовательские
  `.gkpreset` в `Documents/Fedorov/GlitchKnight/Presets`.
- Dirty-флаг `*` — `ValueTree::Listener` на `apvts.state`.
- `PropertiesFile` (`GlitchKnight.settings`): `uiScale`, `tooltips`, `mixLock`.
- Телеметрия: `processBlock` публикует `engine.getInPeakDb()` и
  `engine.getPeakDb()` в `std::atomic<float>` (relaxed), GUI читает 60 Гц.
  Аллокаций/мьютексов в аудио-потоке нет.

### 2.8 Типографика

`make_font_subsets.py` (fontTools) собирает детерминированные сабсеты
`EBGaramond12-Regular.ttf` (`63 840 B`) и `EBGaramond12-Bold.ttf`
(`31 180 B`): Latin-1, типографская пунктуация и `— · * ± ° µ ∞ ×`.
Шрифты вшиты в `GlitchKnightAssets`, поэтому Linux-snapshot и Windows
рендерят одинаковые метрики.

### 2.9 Фиксация окна и масштаб

```cpp
setConstrainer (nullptr);
setResizable (false, false);   // последний policy-вызов
setSize (baseW, baseH);
jassert (! isResizable());
```

Масштабы только дискретные: `85 / 100 / 115 / 130 / 150 %` через прямой
`setSize(round(960·s), round(720·s))`, без `setTransform`.

---

## 3. Инспекция и метрики

### 3.1 UI Pixel Audit (`ui_4b_metrics.json`)

| Метрика | Значение |
| :--- | :--- |
| Размеры | `960×720`, `960×720`, `960×720`, `816×612`, `1440×1080` |
| LED Δ@`0.8·r` / `1.5·r` / `2.85·r` / `3.0·r` | `74.32 / 15.40 / 0.20 / 0.00` |
| LED ring CV @`1.5·r` | `0.005` |
| LED corner Δ | `0.00` |
| ORDER state Δ (px / max) | `1426 / 222.0` |
| SIEGE footswitch Δ | `1610 / 185.7` |
| Preset `*` Δ | `16 / 156.3` |
| A\|B Δ | `209 / 81.0` |
| Mix Lock Δ | `212 / 156.3` |
| Top Bar mean lum | `28.44` |
| Cream (`>225`) fraction | `0.0000` |
| Meter coloured px | `512` |
| Text lum / bar lum | `5.21×` |
| About text px / gold px | `1878 / 215` |
| About overall brightness ratio | `0.367` |

### 3.2 Drift крутилок (пиксельный замер)

| Масштаб | max drift | mean drift |
| :--- | ---: | ---: |
| 100 % | `1.372 px` | `0.925 px` |
| 85 % | `0.811 px` | `0.420 px` |
| 150 % | `0.794 px` | `0.739 px` |

Метод: медианы середин горизонтальных/вертикальных хорд маски диска —
устойчив к повороту блика (интенсивностный центроид давал ложные `8–19 px`).

### 3.3 DSP Regression Smoke

| Тест | Факт | Порог |
| :--- | :--- | :--- |
| Null Test | `max_abs_diff = 0.0`, non-finite `0` | `== 0.0` |
| Silence Sweep | `−200.0 dBFS` | `< −120` |
| 50/50 Phase Comb | `0.003 dB` | `< 0.5` |
| CPU RTF @ 96 kHz | `0.02031` | `< 0.025` |

### 3.4 Ассеты и шрифты

| Актив | Размер |
| :--- | ---: |
| `pedal_body.png` | `1 911 998 B` |
| `knob_black.png` | `319 915 B` |
| `knob_white.png` | `202 823 B` |
| `backdrop_4x3.jpg` | `346 675 B` |
| `fs_base.png` + `fs_button.png` | `105 620 + 113 688 B` |
| `icon_undo.png` + `icon_redo.png` | `4 207 + 4 181 B` |
| `EBGaramond12-Regular.ttf` | `63 840 B` |
| `EBGaramond12-Bold.ttf` | `31 180 B` |
| **Всего `assets/`** | **`3.128 MB`** (бюджет `3.5 MB`) |

### 3.5 Windows x64

| Артефакт | Размер | DLL |
| :--- | ---: | :--- |
| `Glitch Knight.vst3` | `11 584 473 B` | 0 MinGW DLL |
| `Glitch Knight.exe` | `11 537 418 B` | 0 MinGW DLL |
| Экспорты VST3 | `InitDll`, `ExitDll`, `GetPluginFactory` | OK |
| Deploy | `C:\Program Files\Common Files\VST3\GlitchKnight.vst3` | MD5 `0b1534da84495bfd18061c44032d2612` |

### 3.6 Воспроизводимость

Повторный прогон `gk_ui_snapshot` даёт побайтно те же PNG
(`md5sum -c`: 5/5 OK), `calibrate_assets.py` — стабильные
`layout.json` и `fs_button.png`.

---

## 4. Проблемы, аномалии и Edge Cases

1. **`Colour::fromString("#RRGGBB")` в JUCE = ARGB.** Шесть hex-цифр
   трактуются как `0x00RRGGBB`, то есть с alpha `0`. Из-за этого первый
   рендер потерял разделители, золотую линию и градиент метра. Исправлено
   явным разбором RGB в `theme::colourFromString` (с поддержкой `#AARRGGBB`
   и `#RGB`).
2. **JUCE умножает блит изображения на alpha текущей кисти.** После
   `softShadow()` (чёрные эллипсы с alpha) спрайты рисовались с alpha ≈`0.14`
   и выглядели «призрачными». `softShadow` теперь восстанавливает
   `g.setColour(Colours::white)` в конце; все спрайты непрозрачны.
3. **`drawImageTransformed` без центрирования.** Спрайт 512/96 px рисовался
   от `(0,0)` и лишь масштабировался вокруг центра компонента, из-за чего
   уезжал на 5–20 px в зависимости от выбранного мип-уровня. Исправлено
   канонической цепочкой `translate(−w/2,−h/2) → scale → translate(centre)
   → rotate(centre)`.
4. **Направление вращения.** В JUCE положительный угол визуально
   направлен против часовой стрелки (ось Y вниз). Для конвенции
   «12 часов = 0, по часовой» ORDER и крутилки теперь передают `−angle`.
   Контроль: риска `IV` = `237.8°` вместо `239.71°` (погрешность тонкой линии).
5. **APVTS обновляет `ValueTree` таймером.** В headless-снапшоте без
   message loop `isPresetDirty` и LED-состояния не успевали обновиться;
   добавлены явные `updateIndicatorsForSnapshot()` и `markPresetDirty()`,
   которые использует только `gk_ui_snapshot` (в DAW работает штатный таймер).
6. **Метрика drift.** Интенсивностный центроид белой ручки смещён бликом на
   8–19 px; аудит использует медианы середин хорд, что даёт `< 1.5 px`
   на всех масштабах.
7. **CPU RTF.** На 1-секундной пробе стартовые издержки давали `0.028`;
   валидатор использует 4-секундную пробу при 96 kHz — стабильные
   `0.0198–0.0203`.
8. **fontTools `FFTM NOT subset`.** Таблица FFTM не критична для рендера;
   сабсеты детерминированы, предупреждение подавлено в выводе скрипта.
9. **System deploy.** Запись в `Program Files` выполнена через
   `deploy_vst3.sh --system` (UAC), `moduleinfo.json` пропущен безопасным
   fallback, MD5 источника и цели совпали; per-user дубль отсутствует.

---

## 5. Статус `TODO.md` и готовность к `5A`

Закрыто в 4B: все пункты раздела `### 4B` — мип-кэш, LookAndFeel + шрифты,
7 контролов, Top Bar, About, фиксация окна и масштабы, Undo/A-B/Mix Lock,
пресеты, телеметрия, pixel audit, Windows-сборка и деплой.

Не тронуто осознанно (по границам итерации): выдвижная шторка Advanced
(5 вкладок) и векторный `Alchemical Signal Scroll`; кнопка `ADVANCED`
остаётся чистым хуком без треугольника.

### Вопросы к Архитектору перед `5A`
1. Подтверждаем высоту Top Bar `48 px` и размещение `IN/OUT` метра
   (`76×28`, два ряда по `6 px`) как финальный системный стандарт?
2. Для `5A` рисовать шторку поверх корпуса с круглыми spotlight-вырезами под
   крутилки (even-odd) или затемнять весь корпус равномерно?
3. `ADV_SIEGE_LATCH` уже влияет на поведение `SIEGE`; нужно ли дублировать
   переключатель в Top Bar или оставить только в Advanced?
4. Пресеты сохраняются в `Documents/Fedorov/GlitchKnight/Presets` —
   подтверждаем путь и формат `.gkpreset` (XML с корнем
   `GlitchKnightPreset`)?

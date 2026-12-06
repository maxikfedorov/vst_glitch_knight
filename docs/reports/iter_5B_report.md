# ITERATION 5B REPORT — Боевая Advanced-шторка, Alchemical Signal Scroll, MIDI CC Learn и 14 пресетов

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `5B` (боевая C++20/JUCE реализация после RFC 5A)
**Дата:** 2026-12-06
**База:** `5A` (`0e46c1c`) → `4C.2` (`c9fc799`)
**Платформы:** Linux native (`gk_ui_snapshot`, `gk_cli`) + Windows x64 (VST3 / Standalone, MinGW-w64 posix)

---

## 1. Executive Summary

Advanced-шторка переведена из Python-мокапов в боевой C++: 5 вкладок, **41 `ADV_*` +
`SYS_MIDI_CHANNEL` + MIDI CC Map**, 14 заводских пресетов, 5 векторных свитков,
lock-free MIDI CC Learn и телеметрия DI-Brain. Закрытая панель **побайтово совпадает
с 4C** (`max_abs_diff = 0.0`), Top Bar вне кнопки `ADVANCED` не меняется
(`max_abs_diff = 0.0`), `ADVANCED` горит активным золотом (`Δ = 9.76`).

| Гейт 5B | Статус | Факт |
| :--- | :---: | :--- |
| `utf8_source_audit` | **PASS** | `0` сырых не-ASCII байтов/escape вне `fromUTF8` |
| `closed_regression` | **PASS** | closed vs 4C: `max_abs_diff = 0.0` |
| `drawer_clearance` | **PASS** | Top Bar diff `0.0`, `ADVANCED Δ 9.76`, клиренс `14 px` |
| `spotlight_check` | **PASS** | вырезы `0.0`, вуаль `0.661` от базовой яркости |
| `scroll_bracket_clearance` | **PASS** | левый зазор `13 px`, правый `65…137 px` |
| `scroll_5_distinctness` | **PASS** | min diff `6.31`, max corr `0.722`, max IoU `0.270` |
| `scale_150_check` | **PASS** | `1440×1080`, std `49.81` |
| `cc_learn` | **PASS** | learn → preset switch → карта жива |
| `presets_audit` | **PASS** | `14` пресетов, `PURGE_LINK` auto-unlink |
| `preset_audio_sanity` | **PASS** | 14/14: 0 NaN/Inf, peak `−10.01…−0.10 dBFS`, RMS `−32.76…−19.32` |
| `dsp_regression` | **PASS** | Null `0.0`, Silence `−200 dBFS`, Phase `0.0035 dB`, RTF `0.01908` |
| `assets_budget` | **PASS** | **`3.265 MB`**, `14` растров, `0` новых растровых байт |

**Итого: 12/12 гейтов 5B PASS.**
Регрессии: **4C 7/7 PASS**, **3C 14/14 PASS** (включая Dead-Control `53/53`).

Windows: VST3 `11 859 495 B`, Standalone `11 811 928 B`, 0 MinGW DLL,
3 экспорта, MD5 `70922cc7d7f9ad4246e2fb9d850b178e`. Per-user deploy выполнен
и сверен по MD5; system-deploy в `Program Files` заблокирован UAC
(см. §4.7).

---

## 2. Архитектурные и технические решения

### 2.1 `AdvancedDrawer` и геометрия

Новый `src/ui/advanced_drawer.*` читает `assets/advanced_layout.json` из
`GlitchKnightAssets` (текстовый контракт, **0 растровых байт**). Базовые
координаты `960×720` масштабируются через `designScale` (`85/100/115/130/150 %`).

- Шторка: `x=14, y=348, 932×360`, header `34 px`, низ `700`.
- Левая колонка: 5 вкладок `60 px`, gap `3.5`, низ `700`.
- Центр: карточки `104×88` / `104×90`, вертикальная сетка `386…700`.
- Правая колонка: `AlchemicalScroll` `304×314`, низ `700`.
- Анимация: `220 ms`, ease-out-cubic; `Esc`, `×`, повторный `ADVANCED`.
- `RESET TAB`: все параметры активной вкладки → default **одной Undo-транзакцией**.

### 2.2 SpotlightOverlay

`src/ui/spotlight_overlay.*`: `juce::Path::setUsingNonZeroWinding(false)`,
прямоугольник `y=48…348` + `addEllipse` `r=35` вокруг связанных ручек,
alpha `0.42`, `setInterceptsMouseClicks(false, false)`. Слой не блокирует
клики по 5 верхним макрокрутилкам.

### 2.3 Векторные контролы Advanced

`src/ui/adv_controls.*`:

- `AdvMiniKnob` `Ø34`: дуга `−135…+135°`, live readout, double-click reset,
  Shift-fine, wheel, `UndoManager` + `copyState()`, правый клик → MIDI Learn,
  Shift+правый клик → Clear CC, `LINKED TO PURGE` + золотая дуга эффективного
  значения. Драг HPF/LPF/MID GAIN при `PURGE_LINK=true` **снимает LINK в том же
  Undo-жесте**.
- `AdvTogglePill`: контрастная пилюля + **золотая строка значения** снизу,
  без тёмного текста на тёмном фоне.
- `AdvDropdown` / `AdvSegmented`: читаемые PopupMenu/сегменты.
- `AdvNoteStepper`: `ADV_MIDI_NOTE_MIN/MAX` как choice `0..127` с нотами
  `C1…C7`, колесо/клик верх-низ, Undo.
- `AdvInfoCard`: BPF band, FB cap, ORDER awareness, PURGE LINK, CC map.
- На вкладке III золотая точка отмечает контролы активного `CORE_ORDER`;
  все 41 контрол остаются доступными.

### 2.4 `AlchemicalScroll`

`src/ui/alchemical_scroll.*` — 100 % векторный, 5 режимов:

| Режим | Содержимое |
| :--- | :--- |
| `VOX PRIMA` | DI-волна, Gate, BPF-скобка, заливка сустейна (без «листика» TAIL), живой STRIKE/TAIL от атомиков |
| `FILUM TEMPORIS` | рунические засечки CLEAVE, Hann-арки XFADE, 4 формы DRIFT, duck/feedback |
| `SIGILLUM MUTATIONIS` | 5 **кликабельных** пилюль `I..V`, 5 разных сигилов ORDER |
| `CLYPEUS PURGATIONIS` | лог-АЧХ, диагональная штриховка HPF/LPF-зон, PICK **только вверх**, PRE-SAT врезка без пересечений |
| `ROSA VIARUM` | две строгие прямоугольные палаты с двойным контуром, крупная стрелка, PATH над блоками, M/S-компас, нотная лента |

Все 5 свитков имеют внутренний отступ заголовка `30 px` от левого края и
`13 px` до угловых скобок; римские водяные знаки и нижние слоганы удалены.
Минимальный шрифт подписей — `9.5 px`, цвет `#B8A684`.

Клик по пилюле `I..V` пишет `CORE_ORDER` через APVTS + Undo + `copyState()`.
Телеметрия `brainStrike/Tail/Env`, `siegeActive`, `midiNote`, `inPeak` читается
из `std::atomic` (relaxed, `alignas(64)`), 30 Hz, без аллокаций в аудио-потоке.

### 2.5 MIDI CC Learn и персистентность

`src/processor/midi_cc_router.*`:

- `std::array<std::atomic<int>,128>` (`-1` = свободен, `0..52` = индекс APVTS).
- `std::atomic<int> learnTarget`, `lastLearnedCc`, `Revision`.
- В `processBlock`: фильтр `SYS_MIDI_CHANNEL`, захват CC, обновление параметра
  через `setValueNotifyingHost(cc/127)`, без аллокаций/блокировок.
- `PropertiesFile` сохраняется через `AsyncUpdater` (message thread), не из
  аудио-потока.
- Карта пишется в `ValueTree` (`midiCcMap`) в `getStateInformation()` и
  восстанавливается в `setStateInformation()`. Пресеты её **не трогают**.
- Right-click Learn / Shift+right-click Clear на всех 53 параметрах:
  5 верхних крутилок, ORDER, INSTINCT, 2 футсвича, MIX/OUT и 42 контрола шторки.

### 2.6 14 заводских пресетов

`00..06` сохранены без изменения значений. Новые `07..13` начинаются с полного
набора ADV-defaults и затем переопределяют ключевые параметры:

| № | Имя | Идея |
| :--- | :--- | :--- |
| `07` | HLB Thall Octave Scream | `SCREAM`, `−1 st`, micro `+7 c`, comb `6.5 ms/52 %`, PRE-SAT `25 %` |
| `08` | Dynamic Tail Bloom | `INSTINCT=TAIL`, duck `68 %`, FB `24 %`, XFADE `4 ms` |
| `09` | Cyber-Pick Industrial | `CYBER`, Ring/FS `72 %`, SR `8×`, bits `10`, crush `38 %` |
| `10` | Karplus Metallic Percussion | `FORGE`, MIDI follow, pick `85 %`, comb FB `92 %` |
| `11` | Reverse Tape-Stop Ambience | SIEGE latch, Reverse drift, mix `55 %` |
| `12` | Lo-Fi Shoegaze Veil | `VEIL`, mix `38 %`, bits `12`, LPF `7.5 kHz` |
| `13` | Stereo Synth Mutator | `CYBER`, spread `72 %`, `Mutator→Temporal` |

### 2.7 Top Bar и snapshot

- `TopSystemBar::setAdvancedOpen()` + `onAdvancedRequested`; активная кнопка
  использует тот же стиль `#2B1F13 / #F0C76E`, что A/B и Mix Lock.
- `gk_ui_snapshot` расширен: `--iter-5b`, `--cc-learn-test`, `--presets-audit`.
- Снапшоты: closed, 5 вкладок, 5 ORDER-состояний, `tab3_orders_grid`,
  tab4 unlinked, `tab2_scale_150` (`1440×1080`).

---

## 3. Инспекция и метрики

### 3.1 UI / drawer / spotlight

| Метрика | Значение |
| :--- | ---: |
| Closed vs 4C | `max_abs_diff = 0.0` |
| Top Bar вне `ADVANCED` | `max_abs_diff = 0.0` |
| `ADVANCED` active Δ яркости | `9.76` |
| `ADVANCED` RGB (open) | `68.8 / 53.0 / 30.9` |
| Клиренс до подписей | `14 px` |
| Spotlight: связанные ручки | `0.0` |
| Spotlight: вуаль | `0.661` от базовой |
| 150 % | `1440×1080`, std `49.81` |

### 3.2 Свитки

| Метрика | Значение |
| :--- | ---: |
| Левый зазор «скобка → текст» | `13 px` (все 5) |
| Правый зазор | `65…137 px` |
| 5 вкладок: min diff / max corr / max IoU | `6.31 / 0.722 / 0.270` |
| 5 ORDER-сигилов: min diff / max corr / max IoU | `2.90 / 0.319 / 0.198` |

### 3.3 MIDI CC и пресеты

| Тест | Факт |
| :--- | :--- |
| CC Learn | `learned=true`, `survived_preset=true` |
| Factory presets | `14`, `auto_unlink=true` |
| Audio: min peak | `−10.01 dBFS` |
| Audio: max peak (preset 09) | `−0.10 dBFS` |
| Audio: min RMS | `−32.76 dBFS` |
| NaN / Inf | `0` во всех 14 |

### 3.4 DSP smoke

| Тест | Факт |
| :--- | :--- |
| Null Test | `max_abs_diff = 0.0` |
| Silence Sweep | `−200.0 dBFS` |
| 50/50 Phase Comb | `0.0035 dB` |
| CPU RTF @ 96 kHz | `0.01908` |
| 3C full suite | `14/14` gates, Dead-Control `53/53` |

### 3.5 Ассеты

| Метрика | Значение |
| :--- | ---: |
| Всего `assets/` | **`3 423 360 B` = `3.265 MB`** |
| Растровых файлов / байт | `14 / 3 214 713` |
| Новых растровых байт | **`0`** |
| Бюджет | `3.5 MB` |

### 3.6 Артефакты

`docs/reports/iter_5B_plots/`:

- `ui_5b_closed_100.png`
- `ui_5b_tab1_input_100.png` … `ui_5b_tab5_routing_100.png`
- `ui_5b_tab3_order_0..4.png`, `ui_5b_tab3_orders_grid.png`,
  `probe_scroll3_order_0..4.png`
- `ui_5b_tab4_unlinked_100.png`
- `ui_5b_tab2_scale_150.png`
- `presets_5b.json`, `ui_5b_metrics.json`
- `visual_summary_collage.png` (`1920×1680`)

### 3.7 Windows

| Метрика | Значение |
| :--- | ---: |
| VST3 / Standalone | `11 859 495 B` / `11 811 928 B` |
| MinGW DLL | `0` |
| Экспорты | `GetPluginFactory`, `InitDll`, `ExitDll` |
| MD5 | `70922cc7d7f9ad4246e2fb9d850b178e` |
| Per-user deploy | `...\AppData\Local\Programs\Common\VST3\GlitchKnight.vst3`, MD5 OK |
| System deploy | **заблокирован UAC** (см. §4.7) |

---

## 4. Проблемы, аномалии и Edge Cases

1. **`juce::Array::operator[] const` возвращает по значению.** Первая версия
   `AdvancedLayout::getTab()` возвращала `const&` на временный объект; шторка
   падала. Исправлено на `getReference()`.
2. **Двойное масштабирование header-кнопок.** `drawHeader` использовал
   `localRect` внутри уже масштабированного `Graphics`; на 150 % кнопки
   `RESET/×` уезжали. Введён `designRect()` для paint/hit, `localRect()` —
   только для bounds контролов.
3. **Scroll III: кликабельные пилюли.** Клик переключает `CORE_ORDER` через
   `beginNewTransaction` + `beginChangeGesture` + `copyState`, не закрывая шторку.
4. **PURGE_LINK auto-unlink.** `mouseDown` ручки начинает gesture, затем
   выставляет `ADV_PURGE_LINK=0`; Undo возвращает и LINK, и значение ручки.
   Self-test: `auto_unlink=true`, после Undo LINK снова `true`.
5. **CC Learn и пресеты.** Карта хранится вне APVTS, поэтому `loadPreset` её не
   стирает; проверено `learned=true` → `loadPreset(2)` → `survived_preset=true`.
6. **UTF-8 в новых пресетах.** Имена `07..13` используют `fromUTF8` в точке
   вызова; иначе аудит находил `\xc2/\xe2` без `fromUTF8`. Сейчас `0`
   нарушений.
7. **System deploy в `Program Files`.** `Start-Process -Verb RunAs` возвращает
   `InvalidOperationException` (UAC-подтверждение недоступно из текущей
   неинтерактивной сессии). Per-user VST3 задеплоен и сверен по MD5. Для
   обновления system-копии нужно подтвердить UAC вручную и повторить
   `src/scripts/deploy_vst3.sh --system`.

---

## 5. Статус `TODO.md` и вопросы к Архитектору

`TODO.md` обновлён: веха `5B` закрыта полным чеклистом (12/12 гейтов,
14 пресетов, Windows-сборка). `pluginVersion` поднят до `0.5.0`.

### Вопросы к Архитектору
1. **System deploy:** подтвердить UAC и повторить `deploy_vst3.sh --system`,
   или оставить per-user установку как основную?
2. **Scroll III:** оставляем 5 пилюль `I..V` всегда видимыми, или показывать
   только активный Орден с раскрытием по клику?
3. **CC Learn:** right-click = Learn, Shift+right-click = Clear CC. Устраивает
   такая схема без контекстного меню?
4. **`PURGE_LINK`:** auto-unlink при первом драге — утверждаем, или нужно
   сначала спрашивать подтверждение?
5. **14 пресетов:** утверждаем состав/имена `07..13` и порядок, или меняем
   `09 Cyber-Pick Industrial` (пик ровно `−0.10 dBFS`) на более запасной по
   уровню вариант?

---

**Коммит:** `1fa0b46` (`feat(iter-5b): implement advanced drawer, alchemical
scroll and midi cc learn`).

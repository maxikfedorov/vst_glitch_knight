# ITERATION 1B REPORT — Сквозной каркас, APVTS, CLI/UI-стенды, Amp-in-the-Loop и Windows VST3

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `1B` (инженерный конвейер; DSP-математика стадий 1–3 намеренно не писалась)
**Дата:** 2026-12-05
**Коммит реализации:** `3ad7a277e06d4ac909955028b43faa2faa6c4ecd`
(`feat(iter-1b): end-to-end skeleton, APVTS, CLI/UI stands and Windows VST3`)
**Источники:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`, `docs/PLUGIN_PLAYBOOK.md`

---

## 1. Executive Summary

Итерация 1B закрыта: собран и доказан весь сквозной конвейер — Linux CLI,
offscreen UI, Amp-in-the-Loop proxy, кросс-компиляция Windows x64 VST3/Standalone,
strip, проверка зависимостей/экспортов и per-user деплой. `gk_dsp` работает как
честный цифровой pass-through с POD-снимком параметров и lock-free атомарными метриками.
Боевая DSP-математика стадий 1–3 не писалась.

| Гейт | Статус | Ключевой результат |
| :--- | :---: | :--- |
| Linux-сборка (`gk_cli`, `gk_ui_snapshot`) | **PASS** | 3.9 MB / 12 MB |
| Null Test | **PASS** | 18 прогонов, `max|in−out| = 0.0` |
| Silence Sweep | **PASS** | пик `−200.0 dBFS` |
| Multi-SR × Multi-Block | **PASS** | 44.1/48/96 кГц × 16/64/512/2048, 0 NaN/Inf |
| UI Pixel Audit | **PASS** | 100/125/150 %, без провалов в центре |
| Windows VST3/Standalone | **PASS** | 0 MinGW-DLL, все 3 экспорта |
| Деплой в per-user VST3 | **PASS** | MD5 совпал: `cb0efc350204d6dccba5070a16e083c7` |
| Amp-in-the-Loop proxy | **PASS** | `wet_di` → `reamped`, метрики и график |

**Итог:** инженерный фундамент готов к Итерации 2A (проектирование DSP-математики стадий 0–3).

---

## 2. Архитектурные и технические решения

### 2.1. CMake-архитектура

| Таргет | Тип | Назначение | Размер |
| :--- | :--- | :--- | ---: |
| `gk_dsp` | STATIC, PIC | Чистый C++20 pass-through, `juce_core/audio_basics/dsp` | — |
| `GlitchKnightAssets` | `juce_add_binary_data`, PIC | Вшитые `pedal_body.png` + `layout.json` | — |
| `gk_ui` | STATIC, PIC | Processor, Editor, ParameterLayout, Snapshot | — |
| `GlitchKnight_VST3` | MODULE, MinGW | Windows x64 VST3, `-static`, strip | **8.07 MB** |
| `GlitchKnight_Standalone` | EXE, MinGW | Windows x64 Standalone, `-static`, strip | **9.22 MB** |
| `gk_cli` | Linux console | WAV-рендер + JSON-метрики | 3.9 MB |
| `gk_ui_snapshot` | Linux console | Offscreen-рендер Editor | 12 MB |

Ключевые решения:
- `JUCE 7.0.12` подключён shallow-clone в `external/JUCE` (в `.gitignore`).
- `JUCE_WEB_BROWSER=0` и `JUCE_USE_CURL=0` заданы PUBLIC на `gk_dsp`: убирает
  GTK/WebKit-зависимость `juce_gui_extra` на Linux и curl-линковку CLI.
- Кросс-тулчейн: `x86_64-w64-mingw32-gcc/g++-posix`, `-static`,
  `-D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00`, case-shim `Windows.h`,
  `JUCE_VST3_CAN_REPLACE_VST2=0`, `VST3_AUTO_MANIFEST FALSE`.
- `strip --strip-unneeded` повешен POST_BUILD строго на VST3 и Standalone.
- Плагин-таргет линкует `gk_ui` + `juce_audio_utils`; код `createPluginFilter()`
  живёт в `gk_ui` и корректно подтягивается линкером.

### 2.2. APVTS и `ParameterSnapshot`

Итоговый реестр — `docs/PARAMETER_REGISTRY.md`, черновик 1A помечен устаревшим.
Всего **53 автоматизируемых параметра**:
- `CORE_*` — 9 (7 органов + 2 футсвича);
- `SYS_*` — 3 (`MIX`, `OUTPUT`, `MIDI_CHANNEL` c `Omni` по умолчанию);
- `ADV_*` — 41 по пяти вкладкам.

Выполненные правки ревью:
- Из APVTS удалены `SYS_UI_SCALE`, `SYS_TOOLTIPS`, `SYS_RESET_SETTINGS`.
- `SYS_MIX_LOCK` не автоматизируется и хранится отдельным свойством
  `ValueTree` вне дерева APVTS (пресеты его не затирают).
- Один MIDI-канал `SYS_MIDI_CHANNEL` (`Omni`, `1..16`).
- Удалены дубли `ADV_PITCH_INTERVAL`, `ADV_RING_FREQ`, `ADV_FREQSHIFT_HZ`;
  `CORE_DISCORD` — единственный мастер интервала/частоты.
- `CORE_ENGAGE = true`, `CORE_INSTINCT = CONSTANT`.
- `ADV_CLEAVE_DIV` = `1/64, 1/32, 1/32T, 1/16, 1/16T, 1/8, 1/4`.
- `I.SCREAM` — все 7 ступеней манифеста; `IV.FORGE` — `E1..E4`.

`ParameterSnapshot` — плоский POD без `juce::String`/контейнеров, заполняется
один раз на блок из `std::atomic<float>` APVTS. Аллокаций и блокировок в
`processBlock` нет.

### 2.3. Pass-through ядро и шины

`GlitchKnightEngine::processBlock` копирует вход в выход, считает peak/RMS
и публикует их через `std::atomic<float>`. `ScopedNoDenormals` включён.
`isBusesLayoutSupported` разрешает только `mono→mono` и `stereo→stereo`;
Mono и Stereo проверены через `gk_cli` (delta — mono, DI — stereo).
Задержка не добавляется (`getTailLengthSeconds() == 0`).

### 2.4. UI-каркас

`GlitchKnightEditor` 640×683: вшитый `pedal_body.png`, заглушка системного бара
`FEDOROV / GLITCH KNIGHT` + `v0.1.0-skeleton`. Жёсткая фиксация окна:
`setConstrainer(nullptr) → setResizable(false,false) → setSize → jassert(!isResizable())`.
Масштаб — только дискретным `setUiScale()` через прямой `setSize`, без `setTransform`.
Отрендерены 100 % (640×683), 125 % (800×854), 150 % (960×1024).

### 2.5. Amp-in-the-Loop proxy

`src/scripts/reamp_proxy.py`:
1. Детерминированный синтетический 4x12 IR (0.55 с, direct + early reflections
   3–43 мс, резонансы 90/180/400/820 Гц, band-limited 70–7500 Гц).
2. Pre-HPF 80 Гц + mid-push 1.2 кГц.
3. 4x oversampled асимметричный каскадный waveshaper с точным Zero-Point Law.
4. FFT-свёртка с IR, trim, HPF 45 Гц, калибровка RMS −14 dBFS / ceiling −1 dBFS.
5. JSON-метрики: Crest, Sub-Mud `<120 Гц`, Alias `>8 кГц`, centroid, peak/RMS.

### 2.6. Аудит аномалии альфы `bg_gk_v2.png`

Аномалия из 1A **не была багом формулы**. Гистограмма альфы:
ядро корпуса имеет `alpha = 253` (не 255): `exact255 = 0.000021`, median = 253.
Это полупрозрачное ядро 99.2 % опасити. Выполнена нормализация `alpha * 255/253`
с сохранением градиента краёв, затем контент сдвинут вниз на **+47 px** для
центрирования bbox.

| Метрика | До | После |
| :--- | ---: | ---: |
| `exact255_frac` | 0.000021 | 0.625337 |
| median alpha ядра | 253 | 255 |
| mean alpha | 164.953 | 166.180 |
| bbox | (150, 26) … (1064, 1176) | (150, 73) … (1064, 1223) |
| сдвиг Y | — | +47 px |

Результат: `assets/pedal_body.png` 1214×1296, RGBA. `assets/layout.json` фиксирует
canvas, body bbox и placeholder-координаты контролов.

---

## 3. Инспекция и метрики (точные числа)

### 3.1. Null Test

18 прогонов: 4 DI + 5 синтетических проб × `CORE_ENGAGE = 0/1`.
Результат: **все PASS**, `max |in − out| = 0.0` во всех прогонах,
`non_finite_samples = 0`.

| Группа | Файлы | Прогонов | max diff |
| :--- | :--- | ---: | ---: |
| DI | `di_chug_dropE`, `di_clean_arpeggio`, `di_lead_plus24`, `di_scrapes_dead` | 8 | 0.0 |
| Синтетика | delta, 110/440/7000 Гц, sweep 20–20k | 10 | 0.0 |

### 3.2. Silence Sweep Test

Тишина 2 с, быстрый свип 6 ключевых параметров. Выходной пик — **−200.0 dBFS**
(цифровой ноль), `non_finite = 0` во всех прогонах.

| Свип | output peak |
| :--- | ---: |
| `CORE_WRATH 0→1` | −200.0 dBFS |
| `CORE_DISCORD 0→1` | −200.0 dBFS |
| `CORE_PURGE 0→1` | −200.0 dBFS |
| `SYS_MIX 0→1` | −200.0 dBFS |
| `ADV_TEMPORAL_FB 0→96` | −200.0 dBFS |
| `ADV_COMB_FEEDBACK 0→98.5` | −200.0 dBFS |

### 3.3. Multi-SR × Multi-Block

12 комбинаций (`44.1/48/96 кГц` × `16/64/512/2048`), все PASS: 0 NaN/Inf,
`max diff = 0.0`, 0 крэшей.

| SR | RTF min | RTF max |
| ---: | ---: | ---: |
| 44 100 | 0.000041 | 0.000097 |
| 48 000 | 0.000045 | 0.000111 |
| 96 000 | 0.000098 | 0.000213 |

Pass-through RTF ожидаемо далёк от реальной DSP-нагрузки; абсолютный `max RTF = 0.000213`.

### 3.4. Windows-бинарники

| Артефакт | Размер | Запрещённые DLL | Экспорты |
| :--- | ---: | :--- | :--- |
| `Glitch Knight.vst3` | 8.07 MB | **нет** | `GetPluginFactory`, `InitDll`, `ExitDll` |
| `Glitch Knight.exe` | 9.22 MB | **нет** | — |

Зависимости VST3 (только системные Windows):
`ADVAPI32, GDI32, IMM32, KERNEL32, OLEAUT32, SHELL32, SHLWAPI, USER32, VERSION,
WININET, WINMM, WS2_32, WSOCK32, comdlg32, dxgi, msvcrt, ole32`.
`libstdc++-6.dll`, `libgcc_s_*.dll`, `libwinpthread-1.dll` отсутствуют.

Деплой: `/mnt/c/Users/maxik/AppData/Local/Programs/Common/VST3/GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3`
(8.1 MB). Source/dest MD5: `cb0efc350204d6dccba5070a16e083c7` — совпал.
`moduleinfo.json` не сгенерирован: `juce_vst3_helper.exe` не собирался
(`VST3_AUTO_MANIFEST FALSE`), безопасный fallback отработал.

### 3.5. UI Pixel Audit

| Файл | Размер | Уникальных цветов | Alpha coverage | Центр opaque | Central std | Провал | PASS |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: | :---: |
| `ui_skeleton_100.png` | 640×683 | 49 268 | 1.000 | 1.000 | 67.36 | нет | ✅ |
| `ui_skeleton_125.png` | 800×854 | 65 121 | 1.000 | 1.000 | 67.41 | нет | ✅ |
| `ui_skeleton_150.png` | 960×1024 | 80 483 | 1.000 | 1.000 | 67.47 | нет | ✅ |

### 3.6. Amp-in-the-Loop smoke test

| Файл | Peak in/out | RMS in/out | Crest in/out | Sub-Mud in/out | Centroid in/out |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `di_chug_dropE` | −3.22 / −1.00 dBFS | −28.54 / −18.15 | 25.32 / 17.15 dB | 15.26% / 4.42% | 272 / 447 Hz |
| `di_lead_plus24` | −5.71 / −1.00 dBFS | −29.08 / −18.28 | 23.37 / 17.27 dB | 0.05% / 0.24% | 1592 / 1177 Hz |

Поведение стенда адекватно: каб-фильтр убирает sub-mud у chug (15.3% → 4.4%),
компрессия креста 25→17 дБ, у lead ВЧ-центроид снижается кабинетом. Alias `>8 кГц`
остаётся на уровне 6·10⁻⁶ / 1.65·10⁻⁴.

### 3.7. Артефакты

| Артефакт | Путь |
| :--- | :--- |
| Валидация JSON | `docs/reports/iter_1B_plots/validation_iter_1b.json` |
| UI 100/125/150 % | `docs/reports/iter_1B_plots/ui_skeleton_{100,125,150}.png` |
| Amp proxy график | `docs/reports/iter_1B_plots/reamp_proxy_check.png` |
| Сводный коллаж | `docs/reports/iter_1B_plots/visual_summary_collage.png` |
| Synthetic IR | `data/test_inputs/ir_4x12_synthetic.wav` |
| Wet + reamped | `data/iter_1B/wet_*.wav`, `data/iter_1B/reamped_*.wav` |

---

## 4. Проблемы, аномалии и Edge Cases

1. **GTK/WebKit на Linux.** `juce_audio_processors` тянет `juce_gui_extra`, который
   при `JUCE_WEB_BROWSER=1` требует `gtk/gtk.h`. Решение: `JUCE_WEB_BROWSER=0` PUBLIC.
2. **curl-линковка CLI.** `juce_core` по умолчанию использует curl. Решение:
   `JUCE_USE_CURL=0` PUBLIC, без установки дополнительных пакетов.
3. **Alpha 253 у корпуса.** Не баг формулы, а полупрозрачное ядро. Нормализовано;
   числа до/после зафиксированы в §2.6.
4. **Сдвиг корпуса вверх на 47 px.** Центрирование выполнено сдвигом контента
   вниз; bbox теперь (150,73)…(1064,1223) на canvas 1214×1296.
5. **VST3 без `moduleinfo.json`.** Осознанный fallback из-за `VST3_AUTO_MANIFEST FALSE`
   и отсутствия helper под Wine. VST3-модуль и экспорты валидны; при необходимости
   manifest можно сгенерировать отдельно в 2B.
6. **Имена продуктов с пробелами.** Артефакты называются `Glitch Knight.vst3/.exe`;
   deploy-скрипт переименовывает внутренний модуль в `GlitchKnight.vst3` при копировании.
7. **`data/test_inputs/*.wav` в `.gitignore`.** DI-копии и пробы воспроизводятся
   скриптом `make_test_inputs.py`; в git не дублируются 25 MB бинарников.
8. **Pass-through и `CORE_ENGAGE`.** Намеренно: в 1B оба состояния дают цифровой
   ноль разницы, чтобы доказать чистую маршрутизацию до появления DSP.
9. **RTF pass-through не показателен** для бюджета CPU; реальный замер — в 2B
   после включения стадий 0–3.
10. **Ableton Live** не запускался в этой итерации; проверен путь деплоя, MD5 и
    структура бандла. Финальная загрузка в DAW — на стороне Заказчика.

---

## 5. Статус `TODO.md` и вопросы к Архитектору

### Статус
- Итерация **1B закрыта полностью**: все пункты чеклиста отмечены `[x]`.
- `docs/PARAMETER_REGISTRY.md` — финальный реестр 53 параметров; черновик помечен
  устаревшим.
- Следующая — **2A**: RFC/математика Stage 0 (DC/Gate/DI-Brain), Stage 1 (SIEGE),
  Stage 2 (5 Mutator-архетипов), Stage 3 (PURGE/Safety), плюс проектирование
  Advanced-UI и визуализатора.

### Готовность к 2A
- [x] Сквозной Linux CLI и offscreen UI.
- [x] POD-снимок параметров без аллокаций.
- [x] Amp-in-the-Loop стенд и синтетический IR.
- [x] Кросс-сборка, strip, проверка DLL/экспортов, деплой.
- [x] Автотест-матрица 1B и сводный коллаж.

### Вопросы к Архитектору
1. **Порядок 2A:** начинать с полного RFC всех стадий или сначала Stage 0 + Stage 3
   (санитайзинг), затем Temporal/Mutator?
2. **IR:** оставляем синтетический 4x12 как эталон стенда, или Заказчик даст реальный
   IR к началу 2B?
3. **Advanced-UI:** проектировать пять вкладок сразу в 2A или отложить до 3A,
   а в 2B ограничиться лицевой панелью?
4. **`moduleinfo.json`:** нужен ли он для целевой версии Ableton Live, или можно
   оставить fallback до релизной итерации?
5. **Mono/Stereo:** подтверждаем строгое `mono→mono` / `stereo→stereo` без
   `mono→stereo` апмикса (сейчас так)?
6. **Стерео-тесты:** генерировать ли Decorrelated-пробы в 2A, учитывая, что все
   DI near-dual-mono (из 1A)?

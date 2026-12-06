# ITERATION 7 REPORT — Релиз v1.1.0: 9 богемских миниатюр и новый брендинг

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `7` (release v1.1.0)
**Дата:** 2026-12-06
**База:** `v1.0.0` (`81447b2`)
**Платформы:** Linux native (`gk_cli`, `gk_ui_snapshot`) + Windows x64 (VST3 / Standalone, MinGW-w64 posix)
**Статус:** **RELEASED `v1.1.0`**

---

## 1. Executive Summary

`v1.1.0` заменяет векторные диаграммы `AlchemicalScroll` на **9 богемских
миниатюр**: 5 вкладок Advanced и 5 живых состояний `MUTATOR` (`SCREAM`,
`CYBER`, `SHARD`, `FORGE`, `VEIL`). Миниатюры готовятся воспроизводимым
скриптом `prepare_scroll_art.py`: сигнатурное чтение, композитинг на
`#14110D`, квадратный кроп, `512×512` LANCZOS, edge-aware виньетка и JPEG
`q=86`. Бюджет `assets/` поднят до `4.2 MB`; фактический размер — `4.182 MB`.

Обновлён брендинг: `app_icon_src_v2`, `brand_crest_v2`, `nsis_header_src_v2`
автоматически выбираются впереди базовых имён, а выбранный файл и его MD5
фиксируются в `media_M2_assets.json`. Пересобраны 7-слойный `.ico`,
`512×512` RGBA crest и `150×57` 24-bit NSIS header.

`AlchemicalScroll` переписан на кэш из 9 изображений: декодирование один раз,
строго 1:1 рамка (`252×252` на I/II/IV/V и `224×224` на III), двойная
золотая рамка, угловые скобки и кликабельные пилюли `I…V`. Удалена 30-Гц
перерисовка от аудио-атомиков; repaint теперь только на смену вкладки или
`CORE_ORDER`.

| Гейт 7 | Статус | Факт |
| :--- | :---: | :--- |
| `scroll_asset_pipeline` | **PASS** | `9/9` миниатюр `512×512`, distinct, `4.182 MB` |
| `scroll_ui_9_distinct` | **PASS** | 9/9 состояний, `std > 25`, 1:1, без наложений |
| `scroll_source_audit` | **PASS** | кэш, 0 таймеров, пилюли, заголовки |
| `brand_media_audit` | **PASS** | новый `.ico`, crest, NSIS header, v2-источники |
| `release_version` | **PASS** | `1.1.0` в CMake, plugin target и About |
| `readme_release` | **PASS** | `17/17` ссылок, `v1.1.0`, 0 устаревших строк |
| `webp_showcase` | **PASS** | 3/3 RGB `1440×1080` WebP `< 350 KB` |
| `assets_budget` | **PASS** | `4.182 MB`, 23 растра, 9 свитков |
| `windows_binary` | **PASS** | 0 MinGW DLL, 3 экспорта, `.rsrc` |
| `deployed_build` | **PASS** | MD5 установленного VST3 совпал |
| `release_artifacts` | **PASS** | Setup + Portable + `sha256sum -c` PASS |
| `utf8_source_audit` | **PASS** | 0 нарушений |
| `padding_air_audit` | **PASS** | см. §3.4 |
| `legibility_audit` | **PASS** | см. §3.4 |
| `order_discrete_snap` | **PASS** | см. §3.4 |
| `cc_learn` | **PASS** | карта жива после смены пресета |
| `undo_transactions` | **PASS** | один жест на Undo |
| `presets_audit` | **PASS** | `14/14`, auto-unlink |
| `preset_audio_sanity` | **PASS** | см. §3.5 |
| `fast_tanh` | **PASS** | max error `9.61e-5` |
| `hibernation` | **PASS** | speedup `4.30×`, wake latency `0` |
| `dsp_smoke` | **PASS** | Null `0.0`, Silence `-200 dBFS`, Phase `0.0035 dB` |
| `multi_sr_block_fuzz` | **PASS** | `125/125` |
| `cpu_benchmark` | **PASS** | RTF @ 96 kHz `0.01768` |
| `dead_control_3c` | **PASS** | 3C `14/14`, Dead-Control `53/53` |

**Итого: 25/25 гейтов 7 PASS.**

Релизные артефакты:

| Артефакт | Размер | SHA256 |
| :--- | ---: | :--- |
| `GlitchKnight_v1.1.0_Windows_x64_Setup.exe` | `8 491 599 B` | `ba74d7246f0751b8ab36fc1868148f50d41e33e4e3e1d08b1ad4286853b50fab` |
| `GlitchKnight_v1.1.0_Windows_x64_Portable.zip` | `15 823 359 B` | `fe4204a4715adb9a3130931604187ef6347104986780f0e7922f5868b16c9d7c` |

Windows VST3: `12 814 887 B`, MD5 `af8bdd1fdb92455c9ffa631029b156eb`.
Windows Standalone: `13 139 544 B`.
System-deploy в `C:\Program Files\Common Files\VST3\GlitchKnight.vst3`
выполнен, MD5 совпал, per-user дубля нет.

---

## 2. Архитектурные и технические решения

### 2.1 Подготовка 9 миниатюр

`src/scripts/prepare_scroll_art.py`:

- источник открывается `PIL.Image.open` (формат по сигнатуре; 7 из 9 —
  PNG RGBA с расширением `.jpg`);
- альфа композитится на `#14110D`;
- точный центральный квадратный кроп `min(W,H)` и LANCZOS до `512×512`;
- внешние 4 % края измеряются по luma; виньетка к `#15120E` с альфой
  `0.55 → 0` накладывается только при `edge_mean >= 55` (7/9 файлов);
- сохранение: TrueColor RGB JPEG, `quality=86`, `subsampling=1`,
  `optimize=True`, `progressive=True`;
- JSON `docs/reports/iter_7_scroll_assets.json` фиксирует MD5 источника и
  цели, edge mean до/после, `std_luma` и бюджет.

### 2.2 Кэш и отрисовка `AlchemicalScroll`

- 9 JPEG декодируются один раз в конструкторе (`std::array<juce::Image, 9>`)
  из `BinaryData`; в `paint()` декодирования нет.
- Кадр: `252×252` для вкладок I/II/IV/V (`x=26`, `y=50`, нижний воздух
  `12 px`); `224×224` для III (`x=40`, `y=80`, нижний воздух `10 px`).
- Заголовок `EB Garamond Bold 12.8 px`, `#E5BE67`; подзаголовок `11 px`,
  `#CBB996`. На III подзаголовок живой: `I. SCREAM` … `V. VEIL`.
- Пилюли `I…V`: `48×18 px`, шаг `56`, `y=53`; зазор до изображения `9 px`,
  до подзаголовка `11 px`.
- Внешний контур `#15120E`, двойная рамка (`#6E5832` + золото 24 %),
  угловые скобки с воздухом `12 px` до текста.
- Внутри изображения: тёмная врезка, 6-шаговая внутренняя тень и золотая
  обводка `1 px`.
- `mouseDown` по пилюле пишет `CORE_ORDER` через `beginChangeGesture` /
  `setValueNotifyingHost` / `endChangeGesture` и `copyState()` (Undo-friendly).
- 30-Гц `Timer` удалён. `refreshFromState()` делает `repaint()` только при
  изменении `CORE_ORDER`; вкладки и пилюли перерисовывают явно.

### 2.3 Брендинг v2

`prepare_media_assets.py` для слотов `app_icon_src`, `brand_crest`,
`nsis_header_src` сначала ищет `<slot>_v2.*` (любое поддерживаемое
расширение), затем базовое имя. В JSON добавлены `source` и `source_md5`;
консоль печатает выбранный файл.

| Слот | Выбранный источник | MD5 источника |
| :--- | :--- | :--- |
| `app_icon_src` | `user/media/app_icon_src_v2.jpg` | `8663e9fba70445e9f72d91da3862e1e2` |
| `brand_crest` | `user/media/brand_crest_v2.jpg` | `d9ccc042d9a44b96e39df0bc0d4aa3eb` |
| `nsis_header_src` | `user/media/nsis_header_src_v2.jpg` | `b62c96d260435b82d24aab74723eca82` |

### 2.4 Версия и сборка

- `project(... VERSION 1.1.0)` и `juce_add_plugin(... VERSION 1.1.0)`.
- `AboutOverlay`: `v1.1.0 · FEDOROV AUDIO`.
- Windows: clean Release, `-O3 -fno-math-errno -ffp-contract=fast`, `-static`,
  без `-mavx2` / `-march=native`; `strip --strip-unneeded`; `.rc` пересобран
  с новым `glitch_knight.ico`.
- `build_release_artifacts.sh` читает версию из `CMakeLists.txt`.

---

## 3. Инспекция и метрики

### 3.1 Девять миниатюр

| Слот | Байт | MD5 | edge до → после | Виньетка |
| :--- | ---: | :--- | ---: | :---: |
| `scroll_1_input_brain` | `89 409` | `54c9dfc5…` | `48.9 → 48.9` | нет |
| `scroll_2_temporal_siege` | `95 849` | `5e6b91e9…` | `80.5 → 64.9` | да |
| `scroll_3_order1_scream` | `108 324` | `d052dd1f…` | `43.3 → 43.3` | нет |
| `scroll_3_order2_cyber` | `114 196` | `ab7cfbca…` | `83.6 → 67.5` | да |
| `scroll_3_order3_shard` | `107 010` | `394d8343…` | `85.7 → 67.4` | да |
| `scroll_3_order4_forge` | `114 629` | `eda7c06b…` | `69.2 → 57.6` | да |
| `scroll_3_order5_veil` | `97 520` | `cfda484a…` | `84.9 → 67.3` | да |
| `scroll_4_ampprep_purge` | `111 195` | `da44de3b…` | `93.8 → 73.2` | да |
| `scroll_5_routing_midi` | `122 455` | `e5e353a9…` | `81.8 → 60.8` | да |

Итого миниатюры: `960 587 B`. `assets/`: `4 384 917 B = 4.182 MB`,
23 растра (14 прежних + 9 новых), лимит `4.2 MB`.

### 3.2 Брендинг и NSIS

| Артефакт | Размер | MD5 | Проверка |
| :--- | ---: | :--- | :--- |
| `glitch_knight.ico` | `372 526 B` | `5b8a27ec2e05eadf5fe1f8700932e167` | 7 слоёв 32-bit, MD5 ≠ `b0f2ddd7…` |
| `app_icon_256.png` | `149 816 B` | `0deae725c7373da6139bc6e382522397` | `256×256` RGBA |
| `brand_crest.png` | `414 817 B` | `843b343f2fcad9cf760a6bd9e8faaa29` | `512×512` RGBA, углы `~18–20` |
| `nsis_header.bmp` | `25 818 B` | `430ba5d17ceaf39889edcc33ac6a2240` | `150×57`, 24 bpp `BI_RGB` |

`media_M2_assets.json`: 14/14 `SOURCE_REAL`, 0 плейсхолдеров, 0 битых ссылок;
3 бренд-слота используют `*_v2`.

### 3.3 Девять состояний свитка

| Состояние | Кадр | `std` | Зазор заголовка | Зазор пилюль |
| :--- | :---: | ---: | ---: | ---: |
| Tab I | `252×252` | `46.5` | `9 px` | — |
| Tab II | `252×252` | `40.7` | `10 px` | — |
| Tab III · SCREAM | `224×224` | `47.4` | `40 px` | `8 px` |
| Tab III · CYBER | `224×224` | `44.4` | `41 px` | `8 px` |
| Tab III · SHARD | `224×224` | `42.2` | `41 px` | `8 px` |
| Tab III · FORGE | `224×224` | `47.9` | `40 px` | `8 px` |
| Tab III · VEIL | `224×224` | `38.6` | `41 px` | `8 px` |
| Tab IV | `252×252` | `54.4` | `9 px` | — |
| Tab V | `252×252` | `49.1` | `9 px` | — |

Все 9 состояний различны (0 совпадающих хэшей), минимальная средняя разница
между кадрами — `33.95` luma.

### 3.4 Регрессия UI

| Гейт | Значение |
| :--- | :--- |
| `utf8_source_audit` | 0 нарушений |
| `padding_air_audit` | PASS (Top Bar, карточки, свиток) |
| `legibility_audit` | PASS (143 ROI, 0 обрезаний) |
| `order_discrete_snap` | PASS, `0.000°` |
| `cc_learn` | PASS, карта жива после пресета |
| `undo_transactions` | PASS, один жест |
| `presets_audit` | `14/14`, auto-unlink |

### 3.5 Регрессия DSP

| Метрика | Значение |
| :--- | ---: |
| Null Test | `0.0` |
| Silence Sweep | `-200.0 dBFS` |
| 50/50 Phase Comb | `0.0035 dB` |
| Hibernation speedup | `4.30×` |
| Wake latency | `0` samples |
| Active RTF @ 96 kHz | `0.01768` |
| Multi-SR × block × mode fuzz | `125/125` |
| Presets | `14/14` |
| Dead-Control | `53/53`, 3C `14/14` |

### 3.6 Артефакты

`docs/reports/iter_7_plots/`:

- `ui_7_tab1..5_*_100.png`, `ui_7_tab3_order0..4_100.png`
- `ui_7_front_150.png`, `ui_7_tab1_input_150.png`,
  `ui_7_tab3_scream_150.png`, `ui_7_tab4_ampprep_150.png`
- `ui_7_about_100.png`
- `presets_7.json`, `validation_iter_7.json`
- `visual_summary_collage.png` (9 свитков + Tab I/III/IV + брендинг)

`docs/images/`:

- `ui_front_panel.webp`, `ui_advanced_mutator.webp`,
  `ui_advanced_ampprep.webp` — обновлены под v1.1.0.

`dist/`:

- `GlitchKnight_v1.1.0_Windows_x64_Setup.exe`
- `GlitchKnight_v1.1.0_Windows_x64_Portable.zip`
- `SHA256SUMS.txt`

---

## 4. Проблемы, аномалии и Edge Cases

1. **Бюджет `assets/`.** 9 JPEG дали `960 587 B`; после обновления брендинга
   итог `4 384 917 B` (`4.182 MB`) — запас до `4.2 MB` всего `19 102 B`.
   Для удержания бюджета использованы `subsampling=1` и `progressive=True`
   при сохранении `quality=86`.
2. **Edge-aware виньетка.** Два источника уже тёмные по краям
   (`scroll_1` `48.9`, `scroll_3_order1` `43.3`), поэтому виньетка к ним не
   применялась; остальные 7 получили деликатное затемнение.
3. **Формат источников.** 7 из 9 файлов `scroll_*.jpg` фактически PNG RGBA;
   формат определяется `PIL.Image.open`, не расширением.
4. **Иконка.** Новый `.ico` совпал по размеру со старым (`372 526 B`), но
   MD5 отличается (`5b8a27ec…` vs `b0f2ddd7…`), что подтверждает замену
   содержимого, а не только метаданных.
5. **Crest.** Углы нового `brand_crest.png` тёмные (`~18–20` luma), альфа
   непрозрачная (`255`), поэтому скругление/очистка не потребовались.
6. **Repaint.** После удаления 30-Гц таймера свиток не «дышит» от
   аудио-метров; это намеренно: изображение статично, перерисовка только по
   вкладке/Ордену.
7. **`moduleinfo.json`.** System-deploy по-прежнему использует проверенный
   safe fallback без Wine.

---

## 5. Статус `TODO.md` и вопросы к Архитектору

`TODO.md`: веха `7` закрыта, релиз `v1.1.0` отмечен. `CHANGELOG.md`:
блок `[1.1.0] - 2026-12-06`. Отчёт, JSON, коллаж и скриншоты сохранены.

### Вопросы к Архитектору

1. **Миниатюры:** принимаем виньетку у 7/9 файлов и отсутствие затемнения у
   двух уже тёмных?
2. **Бюджет:** `4.182 / 4.2 MB` — оставляем запас `~19 KB` или поднимаем
   лимит до `4.3 MB` на будущие правки?
3. **Пилюли `I…V`:** оставляем `48×18 px` и шаг `56`, или увеличиваем
   кликабельную зону по высоте?
4. **Branding:** `Fedorov Audio` в Add/Remove и `by FEDOROV` в брендинге —
   оставляем как есть?

---

**Коммит:** `release(v1.1.0): add 9 bohemian scroll miniatures and updated
Glitch Knight branding`; тег `v1.1.0`.

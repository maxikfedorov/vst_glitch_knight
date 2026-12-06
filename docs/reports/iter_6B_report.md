# ITERATION 6B REPORT — Релизная упаковка v1.0.0

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Фаза:** `6B` (release packaging)
**Дата:** 2026-12-06
**База:** `6A` (`224f519`)
**Платформы:** Linux native (`gk_cli`, `gk_ui_snapshot`) + Windows x64 (VST3 / Standalone, MinGW-w64 posix)
**Статус:** **RELEASED `v1.0.0`**

---

## 1. Executive Summary

Итерация 6B закрывает релиз `v1.0.0`. Версия поднята во всех точках истины
(`CMakeLists.txt`, `juce_add_plugin VERSION`, `AboutOverlay`), Windows
Standalone получил нативную иконку рыцаря через `windres`, выполнена чистая
Release-сборка Linux и Windows x64, собраны три релизных UI-скриншота
`1440×1080` в TrueColor WebP, обновлён `README.md`, собран NSIS Setup.exe,
Portable ZIP и `SHA256SUMS.txt`, выполнен системный деплой и поставлен
аннотированный тег `v1.0.0`.

| Гейт 6B | Статус | Факт |
| :--- | :---: | :--- |
| `release_version` | **PASS** | `1.0.0` в CMake, plugin target и About |
| `about_snapshot` | **PASS** | `960×720`, `v1.0.0` виден (`1027` ink px) |
| `readme_links` | **PASS** | `17/17` относительных целей, `0` битых |
| `readme_status` | **PASS** | `0` устаревших pre-release формулировок |
| `webp_showcase` | **PASS** | `3/3` RGB `1440×1080` WebP, `< 350 KB` |
| `showcase_states` | **PASS** | ENGAGE янтарный, drawer/tab отличия подтверждены |
| `nsis_audit` | **PASS** | MUI2, x64/admin, VST3 bundle, ARP, uninstaller |
| `release_artifacts` | **PASS** | Setup + Portable + `sha256sum -c` PASS |
| `gitignore_audit` | **PASS** | `0` отслеживаемых build/dist/temp файлов |
| `windows_binary` | **PASS** | 0 MinGW DLL, 3 экспорта, `.rsrc` иконка |
| `deployed_build` | **PASS** | MD5 установленного VST3 совпал |
| `presets_audit` | **PASS** | `14/14` пресетов, auto-unlink |
| `preset_audio_sanity` | **PASS** | max peak `-2.37 dBFS`, 0 NaN/Inf |
| `fast_tanh` | **PASS** | max error `9.61e-5` |
| `hibernation` | **PASS** | speedup `4.73×`, wake latency `0` |
| `dsp_smoke` | **PASS** | Null `0.0`, Silence `-200 dBFS`, Phase `0.0035 dB` |
| `multi_sr_block_fuzz` | **PASS** | `125/125`, 0 NaN/Inf |
| `cpu_benchmark` | **PASS** | RTF @ 96 kHz `0.01995` |
| `dead_control_3c` | **PASS** | 3C `14/14`, Dead-Control `53/53` |
| `utf8_source_audit` | **PASS** | `0` нарушений |
| `assets_budget` | **PASS** | `3.266 MB`, `14` растров, `0` новых байт |

**Итого: 21/21 гейтов 6B PASS.**

Релизные артефакты:

| Артефакт | Размер | SHA256 |
| :--- | ---: | :--- |
| `GlitchKnight_v1.0.0_Windows_x64_Setup.exe` | `7 447 350 B` | `d621f6cbc32ef67040d8aae0e786a51a5a6ec9f977168d50052061270da20cd5` |
| `GlitchKnight_v1.0.0_Windows_x64_Portable.zip` | `13 835 773 B` | `e1aa715584dda2cef7f44d9bc03018d5a85908c359db3787cd865a4cb859c2bc` |

Windows VST3: `11 869 223 B`, MD5 `034baeb040b2897049c5e873a145fd7d`.
Windows Standalone: `12 193 880 B` (иконка добавляет `372 736 B`).
Системный деплой в `C:\Program Files\Common Files\VST3\GlitchKnight.vst3`
выполнен, MD5 источника и цели совпал, per-user дубля нет.

---

## 2. Архитектурные и технические решения

### 2.1 Версия `1.0.0`

- `project(GlitchKnight VERSION 1.0.0)`.
- `juce_add_plugin(... VERSION 1.0.0 ...)` — версия попадает в VST3 metadata
  и Windows version resource.
- `AboutOverlay`: строка `v1.0.0 · FEDOROV AUDIO`; `v0.4.5` удалён.
- `docs/MANIFEST.md` и `TODO.md` переведены в релизный статус.

### 2.2 Иконка Windows Standalone

Добавлен `src/resources/glitch_knight_app.rc.in`, который CMake генерирует в
build-дерево и подключает только к `GlitchKnight_Standalone`. Внутри —
`IDI_ICON1 ICON "<abs>/installer/assets/glitch_knight.ico"`; абсолютный путь
нужен потому, что `windres` разрешает относительные пути от build-каталога.
Иконка 7 слоёв (`16/24/32/48/64/128/256`), в `.exe` присутствует секция
`.rsrc`. VST3 намеренно не трогали — иконка бандла не требуется хостом.

### 2.3 Чистая Release-сборка

- `build_linux`: `-O3 -DNDEBUG` (CMAKE Release), пересобраны `gk_cli` и
  `gk_ui_snapshot`.
- `build_win`: `cmake --build --target clean` + полная пересборка 110 шагов.
- Флаги MinGW: `-O3 -fno-math-errno -ffp-contract=fast`, `-static`; строго
  без `-mavx2` и `-march=native`.
- `strip --strip-unneeded` на VST3 и Standalone; `objdump -p` показывает
  только системные Windows DLL, экспорты `GetPluginFactory` / `InitDll` /
  `ExitDll` — 3/3.
- `moduleinfo.json` через Wine не генерировался: сохранён проверенный safe
  fallback (Ableton Live корректно сканирует бандл без него).

### 2.4 Релизные скриншоты

Новый режим `gk_ui_snapshot ... --iter-6b` рендерит состояния на `150 %`:

| Файл-источник | Состояние |
| :--- | :--- |
| `ui_6b_front_150.png` | preset `01 · I. SCREAM — +24 Lead`, ENGAGE ON, meters `-10/-6` |
| `ui_6b_mutator_150.png` | Advanced III. MUTATOR, spotlight + SCROLL III |
| `ui_6b_ampprep_150.png` | Advanced IV. AMP-PREP, PURGE spotlight + SCROLL IV |
| `ui_6b_about_100.png` | About overlay, проверка строки `v1.0.0` |

Конвертация: Pillow `RGB`, `method=6`, `quality=90`. Передняя панель при
`q=90` дала `384 902 B` — выше бюджета `350 KB`, поэтому для неё применена
одна ступень лестницы `q=88` (`338 672 B`). Две шторки уложились в `q=90`
(`202 390 B` и `186 782 B`). Все три — TrueColor `RGB`, `1440×1080`, `WEBP`.

### 2.5 README и документация

- Бейджи: `status v1.0.0 · released`, `53 parameters`, `14 factory presets`.
- Секция Project Status переписана под факты 6A/6B (53/14, Zero-Idle `~3.97×`,
  0 MinGW DLL, Null/Silence/fuzz/preset-аудит).
- Вместо комментария-заглушки вставлены три реальных скриншота с подписями.
- Audio Demos: шесть benchmark-сценариев + воспроизводимая команда
  `gk_cli` → `reamp_proxy.py` без тяжёлых `.wav` в репозитории.
- Удалены «in development toward v1.0.0», «Stage 2 in development»,
  «Coming with v1.0.0» и упоминание «screenshots coming».
- Исправлены CLI-примеры: `gk_cli` принимает `--in` / `--out`, а не
  `--input` / `--output`.

### 2.6 NSIS Installer

`installer/glitch_knight_installer.nsi` доведён до боевого стандарта:

- Modern UI 2, `Unicode true`, `RequestExecutionLevel admin`, `SetRegView 64`.
- `$PROGRAMFILES64\Common Files\VST3\GlitchKnight.vst3`: старый бандл
  удаляется, затем `File /r` ставит полную структуру; внутренний файл
  переименовывается в `GlitchKnight.vst3` при необходимости.
- `$PROGRAMFILES64\Fedorov Audio\Glitch Knight`: Standalone, `LICENSE`,
  `README.txt`, `Uninstall.exe`.
- Ярлыки в Пуск, Add/Remove Programs: `DisplayVersion = 1.0.0`,
  `Publisher = Fedorov Audio`, `EstimatedSize` через `${GetSize}`.
- PDF-мануал не упоминается; сборка проходит без фиктивных файлов.
- Uninstall удаляет VST3-бандл, `$INSTDIR`, ярлыки и ветки реестра.

### 2.7 Воспроизводимая упаковка

`src/scripts/build_release_artifacts.sh`:

1. Проверяет `makensis`, `zip`, `unzip`, `sha256sum` и наличие бинарников.
2. Собирает staging в `.temp/release_staging` (не попадает в git).
3. Создаёт Portable ZIP с `GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3`,
   `Glitch Knight.exe`, `LICENSE`, `INSTALL_PORTABLE.txt`.
4. Собирает Setup.exe через makensis (0 warnings).
5. Пишет `SHA256SUMS.txt` и проверяет его `sha256sum -c`.
6. Печатает `unzip -l` и размеры.

`dist/` остаётся в `.gitignore`; ни один релизный бинарник не отслеживается.

### 2.8 Деплой

`src/scripts/deploy_vst3.sh --system` после проверки, что Ableton Live
закрыт. Установлен только канонический system-бандл; per-user копия удалена.

---

## 3. Инспекция и метрики

### 3.1 Скриншоты и README

| Метрика | Значение |
| :--- | ---: |
| `ui_front_panel.webp` | `338 672 B`, `q=88`, RGB `1440×1080` |
| `ui_advanced_mutator.webp` | `202 390 B`, `q=90`, RGB `1440×1080` |
| `ui_advanced_ampprep.webp` | `186 782 B`, `q=90`, RGB `1440×1080` |
| README относительные ссылки | `17/17`, 0 битых |
| Устаревшие pre-release фразы | `0` |
| About ink pixels (version band) | `1027` |
| ENGAGE LED RGB @150 % | `[225.8, 179.3, 88.3]` (янтарный) |
| Drawer delta front→mutator | `96.69` |
| Tab delta mutator→ampprep | `7.81` |
| Коллаж | `release_ui_showcase_collage.png`, `1 136 561 B` |

### 3.2 Windows-бинарники

| Метрика | Значение |
| :--- | ---: |
| VST3 | `11 869 223 B` |
| Standalone | `12 193 880 B` |
| VST3 MD5 | `034baeb040b2897049c5e873a145fd7d` |
| MinGW DLL | `0` |
| Экспорты | `GetPluginFactory`, `InitDll`, `ExitDll` |
| `.rsrc` в Standalone | присутствует (7-layer `.ico`) |
| Deployed MD5 | `034baeb040b2897049c5e873a145fd7d` |
| Per-user duplicate | отсутствует |

### 3.3 Релизные артефакты

| Файл | Размер | Проверка |
| :--- | ---: | :--- |
| `GlitchKnight_v1.0.0_Windows_x64_Setup.exe` | `7 447 350 B` | makensis, 0 warnings |
| `GlitchKnight_v1.0.0_Windows_x64_Portable.zip` | `13 835 773 B` | `unzip -l`, 7 entries |
| `SHA256SUMS.txt` | `219 B` | `sha256sum -c` — оба `OK` |

Portable ZIP содержит ровно:

```text
INSTALL_PORTABLE.txt
GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3
Glitch Knight.exe
LICENSE
```

### 3.4 Регрессия DSP/QA v1.0.0

| Метрика | Значение |
| :--- | ---: |
| Null Test | `0.0` |
| Silence Sweep | `-200.0 dBFS` |
| 50/50 Phase Comb | `0.0035 dB` |
| Hibernation speedup | `4.73×` |
| Wake latency | `0` samples |
| Active RTF @ 96 kHz | `0.01995` |
| Idle RTF | `0.00487` |
| Multi-SR × block × mode fuzz | `125/125`, 0 NaN/Inf |
| Presets | `14/14`, max peak `-2.37 dBFS` |
| Dead-Control | `53/53`, 3C `14/14` |
| UTF-8 нарушений | `0` |
| `assets/` | `3.266 MB`, `14` растров, `0` новых растровых байт |

### 3.5 Артефакты проверки

`docs/reports/iter_6B_plots/`:

- `ui_6b_front_150.png`, `ui_6b_mutator_150.png`, `ui_6b_ampprep_150.png`
- `ui_6b_about_100.png`
- `presets_6b.json`
- `validation_iter_6b.json`
- `release_ui_showcase_collage.png`

`docs/images/`:

- `ui_front_panel.webp`, `ui_advanced_mutator.webp`, `ui_advanced_ampprep.webp`

`dist/` (в `.gitignore`, только для GitHub Releases):

- `GlitchKnight_v1.0.0_Windows_x64_Setup.exe`
- `GlitchKnight_v1.0.0_Windows_x64_Portable.zip`
- `SHA256SUMS.txt`

---

## 4. Проблемы, аномалии и Edge Cases

1. **Передняя панель не уложилась в `350 KB` при `q=90`.**
   Причина — плотный фон и градиенты 150 %-снапшота. Применена лестница
   `90 → 88` только к этому файлу; визуальный результат и TrueColor RGB
   сохранены, вес `338 672 B`. Остальные два файла остались в `q=90`.
2. **Предупреждение NSIS `unknown variable VST3_DIR`.** В `${If}
   ${FileExists}` использовался `$VST3_DIR` вместо `${VST3_DIR}`.
   Исправлено; финальная сборка проходит с `0 warnings`.
3. **README CLI-примеры были неверны.** `gk_cli` использует `--in`/`--out`;
   старые `--input`/`--output` заменены, `--preset` убран —
   пресеты задаются через `--param`.
4. **Иконка увеличивает Standalone на `372 736 B`.** Ожидаемо: 7 слоёв
   `.ico` в `.rsrc`. VST3 не изменён по размеру.
5. **`moduleinfo.json`.** Wine-генерация оставлена как safe fallback;
   system-деплой сознательно не пишет `moduleinfo.json`, Ableton Live
   находит плагин по бандлу.
6. **SHA256 Portable ZIP меняется между прогонами** из-за временных меток
   внутри архива. `SHA256SUMS.txt` всегда пересобирается вместе с ZIP и
   проверяется `sha256sum -c`; для публикации используется финальная пара.
7. **`dist/iter_3C_demo/`** — старый демо-каталог, остаётся в `dist/`
   (gitignored) и не входит в релизные артефакты.

---

## 5. Статус `TODO.md` и вопросы к Архитектору

`TODO.md`: все вехи `1A → 6B` отмечены `[x]`, релиз `v1.0.0` закрыт.
`CHANGELOG.md`: добавлен блок `[1.0.0] - 2026-12-06` в формате Keep a
Changelog. Отчёт, JSON-метрики и коллаж сохранены. Тег `v1.0.0` поставлен.

### Инструкция по публикации на GitHub Releases

1. `git push origin master --tags`
2. Создать Release `v1.0.0` с заголовком
   `Glitch Knight v1.0.0 — Pre-Amp DI Signal Mutator`.
3. Приложить из `dist/`:
   `GlitchKnight_v1.0.0_Windows_x64_Setup.exe`,
   `GlitchKnight_v1.0.0_Windows_x64_Portable.zip`, `SHA256SUMS.txt`.
4. Вставить SHA256 и раздел «Installation» из `README.md`.
5. Отметить релиз как **Latest**.

### Вопросы к Архитектору

1. **Front WebP:** принимаем `q=88` для передней панели ради бюджета
   `< 350 KB`, или разрешаем `q=90` + `384 902 B`?
2. **Publisher в Add/Remove:** `Fedorov Audio` (как в брифе 6B) при
   брендинге `by FEDOROV` — утверждаем?
3. **`moduleinfo.json`:** оставляем safe fallback без Wine, или включаем
   генерацию в CI при стабильном Wine?
4. **GitHub:** публикуем `dist/` только через Releases (в git не кладём) —
   подтверждаем?

---

**Коммиты:** `release(v1.0.0): finalize UI screenshots, docs, NSIS installer
and v1.0.0 release`; тег `v1.0.0`.

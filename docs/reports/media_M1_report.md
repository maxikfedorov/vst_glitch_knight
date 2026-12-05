# MEDIA ITERATION M1 REPORT — GitHub-витрина, README, лицензия и медиа-пайплайн

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Итерация:** `M1` (медиа-контур; инженерный DSP/UI-контур не затрагивался)
**Дата:** 2026-12-05
**Ветка:** `feat/media-branding`
**Коммит:** `docs(media): add github branding, README, license and NSIS media pipeline`
**Источники истины:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`,
`docs/PLUGIN_PLAYBOOK.md` (раздел 7), отчёты `iter_1A/1B/2A/2B`.

---

## 1. Executive Summary

Медиа-итерация M1 выполнена полностью. Создан идемпотентный конвейер
`src/scripts/prepare_media_assets.py`, который из девяти реальных исходников
`user/media/` собрал релизные веб-изображения, многослойный Windows `.ico` и
NSIS-битмапы, а затем численно провалидировал каждый артефакт. Написан
флагманский английский `README.md`, полная лицензия GNU GPLv3, `CHANGELOG.md`,
шаблоны GitHub Issues/PR, релизный чеклист и готовый к сборке NSIS Modern UI 2
скрипт.

| Гейт | Статус | Результат |
| :--- | :---: | :--- |
| Инспекция `user/media/` | **PASS** | 9/9 исходников найдены, формат определён через Pillow |
| Веб-ассеты (размеры/вес) | **PASS** | 6/6: точные `W×H`, вес ≤ лимита |
| `app_icon` ICO | **PASS** | 7/7 слоёв `[16,24,32,48,64,128,256]`, каждый RGBA |
| NSIS BMP | **PASS** | 2/2: `RGB`, 24 bpp, `BI_RGB` (compression 0) |
| Fallback-плейсхолдеры | **PASS** | отдельный прогон в temp-root: 9/9 `PLACEHOLDER`, все проверки зелёные |
| README relative links | **PASS** | 9/9 целей существуют |
| NSIS syntax / dry run | **PASS** | `makensis 3.08-2`, код возврата 0 |
| Защита инженерного контура | **PASS** | `src/dsp`, `src/processor`, `src/ui`, `src/cli`, `CMakeLists.txt`, `cmake/`, `TODO.md`, `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md`, `iter_*`, `user/` не изменялись |
| Общий итог | **PASS** | 9/9 ассетов `SOURCE_REAL`, 0 `PLACEHOLDER`, 0 ошибок |

**Ключевой факт:** все девять слотов закрыты реальными артами Заказчика —
плейсхолдеры в релизный набор не попали.

---

## 2. Архитектурные и технические решения

### 2.1. Идемпотентность и разделение ответственности
- `user/media/` открывается только на чтение; запись идёт строго в
  `docs/images/` и `installer/assets/`.
- Формат источника определяется содержимым (`PIL.Image.open`), а не
  расширением. Это принципиально: все девять файлов имеют расширение `.jpg`,
  но фактически являются PNG RGBA (см. раздел 4).
- Повторный прогон с неизменными исходниками даёт те же размеры и вес
  (детерминированные `LANCZOS`-ресемплинг, фиксированные палитры, отсутствие
  случайности и временных меток в изображениях).
- JSON-отчёт перезаписывается целиком; артефакты не накапливаются.

### 2.2. Кадрирование и ресемплинг
- `cover`-логика: сначала центральный кроп под целевое соотношение сторон,
  затем `LANCZOS`-ресемплинг. Пропорции не искажаются.
- `github_social_preview` — строго `1280×640`; `brand_crest` — `512×512` RGBA.
- `nsis_wizard` и `nsis_header` проходят ту же cover-логику и затем
  конвертируются в `RGB`.

### 2.3. Бюджет веса веб-картинок
Фотографические PNG при `1920/1600 px` не помещаются в `450–500 KB` как
true-color. Пайплайн применяет адаптивную лестницу:
`identity → MedianFilter(3) → SMOOTH_MORE → GaussianBlur(0.8)` × палитры
`256…16` цветов. Из всех комбинаций, уложившихся в лимит, выбирается вариант с
**наибольшим числом цветов** (наименее разрушительный). Итоговые значения веса:
`400.3–497.2 KB`. Это осознанный компромисс: репозиторий остаётся лёгким, а
визуал — стилизованным под гравюру/фреску.

### 2.4. Windows `.ico`: собственная запись DIB-кадров
Стандартный writer Pillow упаковывает все кадры ICO как PNG. NSIS 3.x
отказывается загружать такой файл как иконку инсталлятора
(`Error while loading icon`). Реализован собственный writer:
`ICONDIR` + 7 × `ICONDIRENTRY` + 32-битные BGRA DIB-кадры с AND-маской
(alpha-канал заполнен, маска нулевая). Формально это RGBA-слои, но в
классическом BMP-представлении, которое понимают и Windows, и NSIS.

### 2.5. NSIS-битмапы
`nsis_wizard.bmp` — `164×314`, `nsis_header.bmp` — `150×57`. Сохранение через
Pillow `format="BMP"` для режима `RGB` даёт несжатый `BI_RGB` 24 bpp. После
записи скрипт читает сырой заголовок (`offset 28 = bpp`, `offset 30 =
compression`) и подтверждает `24 / 0`, а также `mode == "RGB"` при повторном
открытии.

### 2.6. Умный fallback
Для каждого слота при отсутствии источника рисуется стилизованная
средневековая заглушка в палитре проекта (`#0F1115`, `#D8C7A4`, `#9E2A2B`,
`#C9A24B`) с подписью слота и меткой `PLACEHOLDER`. Поддержаны все целевые
разрешения, включая компактный режим для `150×57` и геральдический щит для
креста/иконки. Fallback проверен отдельным прогоном с пустым `user/media/`:
9/9 слотов собраны и прошли те же проверки.

### 2.7. README и юридическая обвязка
- README написан на английском, без выдуманных фич: пять Орденов и Advanced-
  вкладки описаны по `MANIFEST.md`/`PARAMETER_REGISTRY.md`, а статус явно
  помечен как **in development toward `v1.0.0`** с оговоркой, что Stage 2
  (Harmonic Mutator) ещё в разработке, а скриншоты финального UI появятся
  после UI-итераций.
- Добавлены слоты-комментарии под будущие UI-скриншоты и аудио-демо.
- `LICENSE` — полный официальный текст GNU GPLv3 (674 строки,
  MD5 `1ebbd3e34237af26da5dc08a4e440464`), обязательный для GPL-сборки JUCE 7.
- `CHANGELOG.md` — Keep a Changelog; факты только из отчётов 1A/1B/2A/2B.

---

## 3. Инспекция и метрики

### 3.1. Исходники `user/media/`

| Файл | Фактический формат | Размер, px | Режим | Вес, MB |
| :--- | :--- | :--- | :--- | ---: |
| `app_icon_src.jpg` | PNG | 2048×2048 | RGBA | 4.22 |
| `brand_crest.jpg` | PNG | 2048×2048 | RGBA | 6.66 |
| `github_social_preview.jpg` | PNG | 2912×1440 | RGBA | 6.66 |
| `hero_banner.jpg` | PNG | 3168×1344 | RGBA | 6.17 |
| `nsis_header_src.jpg` | PNG | 3168×1344 | RGBA | 6.07 |
| `nsis_wizard_src.jpg` | PNG | 1536×2752 | RGBA | 5.84 |
| `pedal_showcase.jpg` | PNG | 2752×1536 | RGBA | 6.66 |
| `promo_alchemical_signal.jpg` | PNG | 2752×1536 | RGBA | 7.57 |
| `promo_studio_rig.jpg` | PNG | 2752×1536 | RGBA | 6.34 |

### 3.2. Выходные веб-ассеты

| Целевой файл | Требуемый размер | Факт | Режим | Вес | Лимит | Статус |
| :--- | :--- | :--- | :--- | ---: | ---: | :---: |
| `docs/images/hero_banner.png` | 1920 (21:9) | 1920×823 | P (indexed RGB) | 497.2 KB | < 500 KB | **PASS** |
| `docs/images/github_social_preview.png` | 1280×640 | 1280×640 | P | 463.4 KB | < 500 KB | **PASS** |
| `docs/images/pedal_showcase.png` | 1600 (16:9) | 1600×900 | P | 432.0 KB | < 450 KB | **PASS** |
| `docs/images/promo_studio_rig.png` | 1600 (16:9) | 1600×900 | P | 400.3 KB | < 450 KB | **PASS** |
| `docs/images/promo_alchemical_signal.png` | 1600 (16:9) | 1600×900 | P | 431.4 KB | < 450 KB | **PASS** |
| `docs/images/brand_crest.png` | 512×512 RGBA | 512×512 | RGBA | 448.3 KB | — | **PASS** |
| `docs/images/app_icon_256.png` | 256×256 RGBA | 256×256 | RGBA | 71.4 KB | — | **PASS** |

> `21:9` при ширине 1920 математически даёт `822.86 px`; принята высота `823 px`
> (отклонение соотношения < 0.02 %). Все остальные размеры точные.

### 3.3. `installer/assets/glitch_knight.ico`

| Параметр | Значение | Статус |
| :--- | :--- | :---: |
| Слои | 16, 24, 32, 48, 64, 128, 256 (7 шт.) | **PASS** |
| Формат кадров | 32-bit BGRA DIB, alpha-канал, AND-маска | **PASS** |
| Режим при декодировании | `RGBA` для каждого слоя | **PASS** |
| Размер файла | 372 526 B (363.8 KB) | **PASS** |

### 3.4. NSIS-битмапы

| Файл | Размер | Режим | bpp | Compression | Вес | Статус |
| :--- | :--- | :--- | :---: | :---: | ---: | :---: |
| `installer/assets/nsis_wizard.bmp` | 164×314 | RGB | 24 | 0 (`BI_RGB`) | 150.9 KB | **PASS** |
| `installer/assets/nsis_header.bmp` | 150×57 | RGB | 24 | 0 (`BI_RGB`) | 25.2 KB | **PASS** |

### 3.5. JSON-отчёт пайплайна
`docs/reports/media_M1_assets.json`:

```json
{
  "assets_total": 9,
  "source_real": 9,
  "placeholders": 0,
  "assets_failed": 0,
  "readme_links_total": 9,
  "readme_links_missing": 0,
  "pass": true
}
```

### 3.6. Проверка целостности ссылок README

| Цель | Существует |
| :--- | :---: |
| `LICENSE` | да |
| `docs/DEPLOY_VST3.md` | да |
| `docs/MANIFEST.md` | да |
| `docs/PARAMETER_REGISTRY.md` | да |
| `docs/images/brand_crest.png` | да |
| `docs/images/hero_banner.png` | да |
| `docs/images/pedal_showcase.png` | да |
| `docs/images/promo_alchemical_signal.png` | да |
| `docs/images/promo_studio_rig.png` | да |

Якорные ссылки (`#why-pre-amp`, `#face-controls` и т.д.) и внешние
`shields.io`/GitHub URL проверяются отдельно; битых относительных путей — 0.

### 3.7. NSIS dry run

| Параметр | Значение |
| :--- | :--- |
| Версия | MakeNSIS 3.08-2 |
| Скрипт | `installer/glitch_knight_installer.nsi` |
| Команда | `makensis -DVERSION=1.0.0 -DSRC_VST3=… -DSRC_EXE=… -DOUTFILE=/tmp/…` |
| Результат | код 0, exe 791 582 B в `/tmp/opencode/` |
| Релизный артефакт | **не создавался** (staging — фиктивные файлы, выход во временный каталог) |

Скрипт ставит VST3 в `$PROGRAMFILES64\Common Files\VST3\GlitchKnight.vst3`,
Standalone — в `$INSTDIR`, создаёт ярлык в Пуск, `Uninstall.exe`, ключи
Add/Remove Programs и `App Paths`, проверяет x64 и `RequestExecutionLevel admin`.

### 3.8. Созданные файлы

| Путь | Назначение |
| :--- | :--- |
| `src/scripts/prepare_media_assets.py` | идемпотентный конвейер + верификация + JSON |
| `docs/images/*.png` (7) | веб-витрина |
| `installer/assets/glitch_knight.ico` | иконка инсталлятора/приложения |
| `installer/assets/nsis_wizard.bmp`, `nsis_header.bmp` | MUI2-графика |
| `README.md` | флагманская витрина (EN) |
| `LICENSE` | GNU GPLv3, 674 строки |
| `CHANGELOG.md` | Keep a Changelog + вехи 1A–2B |
| `.github/ISSUE_TEMPLATE/bug_report.md` | баг-репорт с DAW/OS/SR/Buffer/Mode/Preset |
| `.github/ISSUE_TEMPLATE/feature_request.md` | запрос фичи |
| `.github/PULL_REQUEST_TEMPLATE.md` | PR-чеклист инвариантов |
| `installer/glitch_knight_installer.nsi` | NSIS MUI2 x64 |
| `docs/RELEASE_CHECKLIST.md` | публикация `v1.0.0` |
| `docs/reports/media_M1_assets.json` | машинная валидация |

---

## 4. Проблемы, аномалии и Edge Cases

1. **Расширение `.jpg` не соответствует содержимому.** Все девять исходников —
   PNG RGBA, переименованные в `.jpg`. Конвейер определяет формат по сигнатуре,
   поэтому конвертация корректна. Заказчику рекомендуется в будущем не менять
   расширения вручную.
2. **PNG-бюджет vs фотографический контент.** True-color PNG при 1600–1920 px
   даёт 537–671 KB. Применена адаптивная индексированная палитра с
   предварительным denoise. Визуально это укладывается в стилистику гравюры;
   при желании заказчика можно перейти на WebP и поднять качество (потребует
   замены расширений в README).
3. **`hero_banner` на границе лимита.** 497.2 KB при лимите 500 KB. Запас
   всего ~2.8 KB; при замене арта пайплайн автоматически подберёт другую
   палитру, но вес нужно контролировать по JSON.
4. **NSIS не принял PNG-кадры ICO.** Pillow по умолчанию пишет PNG-сжатые
   кадры; NSIS 3.08 не смог загрузить иконку. Исправлено собственной записью
   DIB-кадров; проверено повторным `makensis`.
5. **Относительные пути NSIS.** `${__FILEDIR__}` при вызове
   `makensis installer/script.nsi` раскрывается в относительный `installer/`,
   а makensis меняет CWD на каталог скрипта. Пути переведены на
   `assets/...` и `../...` относительно каталога скрипта — работает и при
   относительном, и при абсолютном вызове.
6. **Fallback-плейсхолдеры проверены изолированно.** Прогон в
   `/tmp/opencode/gk_placeholder_test` с пустым `user/media/` дал 9/9
   `PLACEHOLDER` и `PASS`. Реальные артефакты не перезаписывались.
7. **Инженерный контур не тронут.** `git status` по защищённым путям пуст;
   единственные новые файлы — медиа-контур и отчёт.

---

## 5. Статус и вопросы к Архитектору

### Что закрыто
- [x] Конвейер медиа-ассетов + JSON-валидация.
- [x] README (EN), LICENSE (GPLv3), CHANGELOG.
- [x] GitHub Issue/PR-шаблоны.
- [x] NSIS MUI2 x64 + иконка/битмапы + dry run.
- [x] `docs/RELEASE_CHECKLIST.md`.
- [x] Отчёт M1.

### Что нужно утвердить / заменить перед `v1.0.0`
1. **URL репозитория.** В README/CHANGELOG/NSIS используется
   `https://github.com/FEDOROV/GlitchKnight`. Если организация/имя репозитория
   другие — заменить одной командой:
   `grep -rl 'FEDOROV/GlitchKnight' README.md CHANGELOG.md installer docs | xargs sed -i 's|FEDOROV/GlitchKnight|<org>/<repo>|g'`.
2. **Финальные UI-скриншоты.** В README оставлен комментарий
   `SLOT: Real Plugin UI & Alchemical Visualizer screenshots (Iter 4B/5B)`;
   после UI-итераций вставить три изображения и перезапустить пайплайн.
3. **Аудио-демо.** Блок `Audio Demos — Coming with v1.0.0` ждёт рендеров
   Amp-in-the-Loop.
4. **Версия проекта.** В `CMakeLists.txt` сейчас `0.1.0`; на релизе
   release owner поднимает до `1.0.0` (инженерный контур — вне зоны M1).
5. **Топики GitHub и Social Preview.** Настраиваются вручную по чеклисту
   (раздел 1 `docs/RELEASE_CHECKLIST.md`).

### Риски
- Индексированная палитра веб-картинок может не понравиться Заказчику при
  полноэкранном просмотре. Альтернатива — WebP/JPEG с сохранением имён
  (потребует правки README), либо поднятие бюджета до 800 KB.
- NSIS dry run не заменяет финальную установку в Windows и проверку в Ableton
  Live — это остаётся релизным гейтом итерации 6.

# MEDIA ITERATION M2 REPORT — Интеграция пяти средневековых чертежей (Plates I–V)

**Проект:** Glitch Knight by FEDOROV — Pre-Amp DI Signal Mutator
**Итерация:** `M2` (медиа-контур; инженерный DSP/UI-контур не затрагивался)
**Дата:** 2026-12-06
**Коммит:** `docs(media): integrate five medieval schematic plates into README and media pipeline`
**Источники истины:** `AGENTS.md`, `docs/MANIFEST.md`, `docs/reports/media_M1_report.md`,
`user/media/` (read-only).

---

## 1. Executive Summary

Медиа-итерация M2 выполнена полностью. Конвейер `src/scripts/prepare_media_assets.py`
расширен под пять чертежей Plates I–V и переведён с индексированного PNG на
TrueColor WebP/JPEG. Все четыре фото-баннера M1 и GitHub social preview были в
`mode == 'P'`; они переведены в TrueColor `RGB` и старые `.png`-дубли удалены.
Пять пластин встроены в `README.md` как музейное издание: Mermaid-блок удалён,
Plate I заменила его, Plate II–V разнесены по смысловым секциям, Plate V убрана
в сворачиваемый `<details>`.

| Гейт | Статус | Результат |
| :--- | :---: | :--- |
| Инспекция `user/media/` | **PASS** | 14/14 исходников; формат определён по сигнатуре (все `.jpg` — реально PNG RGBA) |
| Пластины I–V | **PASS** | 5/5 `SOURCE_REAL`, `RGB`, ширина `1600 px`, aspect ratio сохранён, вес `< 550 KB` |
| Апгрейд баннеров M1 | **PASS** | 4/4 `P` → TrueColor `RGB` WebP; 0 индексированных PNG осталось |
| Social preview | **PASS** | `1280×640`, TrueColor JPEG `quality=92` |
| `brand_crest` / `app_icon_256` | **PASS** | TrueColor `RGBA` PNG сохранены |
| README relative links | **PASS** | 14/14 целей существуют, 0 битых |
| README Mermaid | **PASS** | Блок удалён, `mermaid_block_present == false` |
| Мёртвые M1 PNG | **PASS** | 0 файлов в `docs/images/`, 0 ссылок в README |
| Защищённый инженерный контур | **PASS** | `git status` по защищённым путям пуст |
| Общий итог | **PASS** | 14/14 ассетов, 5/5 пластин, 0 `PLACEHOLDER`, 0 ошибок |

**Ключевой факт:** все 14 слотов закрыты реальными артами Заказчика, плейсхолдеры
в релизный набор не попали. Пластина III (`plate_3_five_orders.webp`) — самая
тяжёлая: `525.2 KB` при бюджете `550 KB`; снижение качества до `88/85` не
потребовалось, все пять пластин сохранены в `quality=92`, `method=6`.

---

## 2. Архитектурные и технические решения

### 2.1. Явная карта источников (пробелы, точки, запятые, `&`)
Имена пяти исходников не совпадают со stem целевых слотов. В `PlateSpec` введено
поле `source_name`, поэтому доступ идёт через `pathlib.Path` точным именем:

| Слот | Исходный файл |
| :--- | :--- |
| `plate_1_signal_flow` | `plate_1_signal_flow.jpg` |
| `plate_2_preamp_alchemy` | `Plate II. Alchemy of Pre-Amp.jpg` |
| `plate_3_five_orders` | `Plate_3_codex.jpg` |
| `plate_4_anatomy_relic` | `Plate IV. Anatomy of the Relic.jpg` |
| `plate_5_dynamics_kinetics` | `Plate V. DI-Brain, SIEGE & PURGE.jpg` |

Реальный формат определяется `PIL.Image.open` (сигнатура), а не расширением:
все пять файлов имеют расширение `.jpg`, но фактически являются PNG RGBA
`2752×1536`.

### 2.2. TrueColor WebP с сохранением aspect ratio
- Пластины ресемплируются строго по ширине: `1600 px`, высота вычисляется как
  `round(1600 × H / W)`; для всех пяти источников `2752×1536` это `1600×893`
  (отклонение aspect ratio < 0.05 %).
- Сохранение: `Pillow` `format="WEBP"`, `quality=92`, `method=6`, режим `RGB`.
- Бюджет `< 550 KB`; лестница `92 → 88 → 85` реализована, но не активировалась:
  все файлы уложились в `quality=92`.
- Индексированная палитра для пластин и фото-баннеров запрещена; верификатор
  отдельно проверяет `mode == "RGB"` и `format == "WEBP"`.

### 2.3. Апгрейд баннеров M1
- M1-баннеры были сохранены в `mode == 'P'` (индексированный 8-битный PNG).
- Четыре фото-баннера (`hero_banner`, `pedal_showcase`, `promo_studio_rig`,
  `promo_alchemical_signal`) переведены в TrueColor `RGB` WebP (`quality=90`,
  `method=6`), старые `.png` удалены после успешной записи.
- `github_social_preview` переведён в TrueColor JPEG (`quality=92`,
  progressive), строго `1280×640`, старый `.png` удалён.
- `brand_crest.png` и `app_icon_256.png` остались TrueColor `RGBA` PNG.

### 2.4. Идемпотентность и защита от «мусора»
- `user/media/` открывается только на чтение.
- Удаление устаревших `.png` выполняется лишь после успешной записи нового
  ассета и его верификации.
- Повторный прогон с неизменными исходниками детерминирован: фиксированные
  `LANCZOS`, `quality`, `method`, отсутствие случайности/времени в изображениях.
- JSON-отчёт перезаписывается целиком в `docs/reports/media_M2_assets.json`.

### 2.5. Композиция README
- **Plate I** заменила Mermaid-блок в `Why Pre-Amp?` (подраздел
  *Plate I — Full Pre-Amp Signal Flow*), с alt-текстом и подписью.
- **Plate II** стоит непосредственно после физики IMD/IMD-Choking; `promo_studio_rig`
  вынесен ниже, в витрину «где это живёт», между ними текст и подписи.
- **Plate III** вставлена над таблицей архетипов; `promo_alchemical_signal`
  перенесён в *Pedal Showcase* как отдельная галерейная иллюстрация с текстом.
- **Plate IV** стоит прямо над таблицей `Face Controls`.
- **Plate V** убрана в `<details><summary>Deep Dive Diagram…</summary>` в
  *Engineering & DSP Highlights*.
- Слот под будущие UI-скриншоты (`Iter 4B/5B`) и блок аудио-демо сохранены.

---

## 3. Инспекция и метрики

### 3.1. Исходники пластин

| Исходный файл | Фактический формат | Размер, px | Режим | Вес, MB |
| :--- | :--- | :--- | :--- | ---: |
| `plate_1_signal_flow.jpg` | PNG | 2752×1536 | RGBA | 7.50 |
| `Plate II. Alchemy of Pre-Amp.jpg` | PNG | 2752×1536 | RGBA | 7.76 |
| `Plate_3_codex.jpg` | PNG | 2752×1536 | RGBA | 9.08 |
| `Plate IV. Anatomy of the Relic.jpg` | PNG | 2752×1536 | RGBA | 7.15 |
| `Plate V. DI-Brain, SIEGE & PURGE.jpg` | PNG | 2752×1536 | RGBA | 7.52 |

### 3.2. Выходные пластины (`docs/images/`)

| Целевой файл | Размер | Режим | Формат | Quality | Вес | Бюджет | Статус |
| :--- | :--- | :--- | :--- | :---: | ---: | ---: | :---: |
| `plate_1_signal_flow.webp` | 1600×893 | RGB | WEBP | 92 | 372.3 KB | < 550 KB | **PASS** |
| `plate_2_preamp_alchemy.webp` | 1600×893 | RGB | WEBP | 92 | 334.4 KB | < 550 KB | **PASS** |
| `plate_3_five_orders.webp` | 1600×893 | RGB | WEBP | 92 | 525.2 KB | < 550 KB | **PASS** |
| `plate_4_anatomy_relic.webp` | 1600×893 | RGB | WEBP | 92 | 339.0 KB | < 550 KB | **PASS** |
| `plate_5_dynamics_kinetics.webp` | 1600×893 | RGB | WEBP | 92 | 372.4 KB | < 550 KB | **PASS** |

### 3.3. Апгрейд баннеров и прочие ассеты

| Слот | Выход | Размер | Режим | Формат | Вес | Старый PNG |
| :--- | :--- | :--- | :--- | :--- | ---: | :---: |
| `hero_banner` | `hero_banner.webp` | 1920×823 | RGB | WEBP q90 | 155.0 KB | удалён |
| `github_social_preview` | `github_social_preview.jpg` | 1280×640 | RGB | JPEG q92 | 186.0 KB | удалён |
| `pedal_showcase` | `pedal_showcase.webp` | 1600×900 | RGB | WEBP q90 | 231.0 KB | удалён |
| `promo_studio_rig` | `promo_studio_rig.webp` | 1600×900 | RGB | WEBP q90 | 164.7 KB | удалён |
| `promo_alchemical_signal` | `promo_alchemical_signal.webp` | 1600×900 | RGB | WEBP q90 | 404.1 KB | удалён |
| `brand_crest` | `brand_crest.png` | 512×512 | RGBA | PNG | 448.3 KB | — |
| `app_icon_src` | `installer/assets/glitch_knight.ico` | 256×256 | RGBA | ICO (7 слоёв) | 363.8 KB | — |
| `nsis_wizard_src` | `installer/assets/nsis_wizard.bmp` | 164×314 | RGB | BMP 24 bpp BI_RGB | 150.9 KB | — |
| `nsis_header_src` | `installer/assets/nsis_header.bmp` | 150×57 | RGB | BMP 24 bpp BI_RGB | 25.2 KB | — |

> `21:9` при ширине 1920 даёт `822.86 px`; принята высота `823 px`
> (отклонение соотношения < 0.02 %), как в M1.

### 3.4. Сводка JSON (`docs/reports/media_M2_assets.json`)

```json
{
  "assets_total": 14,
  "source_real": 14,
  "placeholders": 0,
  "assets_failed": 0,
  "plates_total": 5,
  "plates_source_real": 5,
  "plates_pass": true,
  "readme_links_total": 14,
  "readme_links_missing": 0,
  "mermaid_block_present": false,
  "hygiene_pass": true,
  "stale_png_remaining": 0,
  "pass": true
}
```

### 3.5. Аудит относительных ссылок README

| Цель | Существует |
| :--- | :---: |
| `LICENSE` | да |
| `docs/DEPLOY_VST3.md` | да |
| `docs/MANIFEST.md` | да |
| `docs/PARAMETER_REGISTRY.md` | да |
| `docs/images/brand_crest.png` | да |
| `docs/images/hero_banner.webp` | да |
| `docs/images/pedal_showcase.webp` | да |
| `docs/images/promo_alchemical_signal.webp` | да |
| `docs/images/promo_studio_rig.webp` | да |
| `docs/images/plate_1_signal_flow.webp` | да |
| `docs/images/plate_2_preamp_alchemy.webp` | да |
| `docs/images/plate_3_five_orders.webp` | да |
| `docs/images/plate_4_anatomy_relic.webp` | да |
| `docs/images/plate_5_dynamics_kinetics.webp` | да |

Итого `14/14`, битых ссылок `0`. Якорные ссылки и внешние `shields.io`/GitHub
URL проверяются отдельно и не входят в относительный аудит.

### 3.6. Изменённые/созданные файлы

| Путь | Действие |
| :--- | :--- |
| `src/scripts/prepare_media_assets.py` | расширен под WebP/JPEG, пластины, телеметрию, гигиен-проверки |
| `docs/images/plate_1..5*.webp` | созданы (5) |
| `docs/images/hero_banner.webp` | создан |
| `docs/images/pedal_showcase.webp` | создан |
| `docs/images/promo_studio_rig.webp` | создан |
| `docs/images/promo_alchemical_signal.webp` | создан |
| `docs/images/github_social_preview.jpg` | создан |
| `docs/images/*.png` (5 старых) | удалены |
| `README.md` | Mermaid → Plate I; Plate II–V интегрированы |
| `docs/RELEASE_CHECKLIST.md` | M2 JSON, PDF-мануал, обновлённые проверки |
| `docs/reports/media_M2_assets.json` | машинная телеметрия |
| `.gitignore` | проверен: `user/media/` уже исключён, изменений не требовалось |

### 3.7. Защита инженерного контура

`git status --short` по путям `src/dsp`, `src/processor`, `src/ui`, `src/cli`,
`CMakeLists.txt`, `cmake/`, `TODO.md`, `docs/MANIFEST.md`,
`docs/PARAMETER_REGISTRY.md`, `user/` — **пуст**. Ни один защищённый файл не
изменён и не удалён.

---

## 4. Проблемы, аномалии и Edge Cases

1. **Расширение `.jpg` снова не соответствует содержимому.** Все 14 исходников —
   PNG RGBA. Конвейер определяет формат по сигнатуре, поэтому конвертация
   корректна. Заказчику рекомендуется не переименовывать файлы вручную.
2. **`plate_3_five_orders.webp` на границе бюджета.** `525.2 KB` при лимите
   `550 KB`; запас `24.8 KB`. Все пластины уложились в `quality=92`, лестница
   `88/85` не потребовалась. При замене арта вес нужно контролировать по JSON.
3. **Индексированные PNG M1.** Все четыре фото-баннера и social preview были
   `mode == 'P'`. После апгрейда в `docs/images/` не осталось ни одного
   индексированного PNG; `brand_crest`/`app_icon_256` — честный `RGBA`.
4. **Удаление старых PNG.** Выполняется после успешной записи и верификации
   нового файла; при сбое конвертации старый ассет не теряется.
5. **README-гигиена.** Добавлены две машинные проверки: отсутствие
   ```` ```mermaid ```` и отсутствие ссылок на M1 PNG; обе зелёные.
6. **`.venv` — симлинк.** Локальное окружение указывает на общий `.venv`
   соседнего проекта; в коммит не попадает (исключается локально, tracked-файлы
   не меняются).
7. **Будущие UI-скриншоты.** Слот-комментарий сохранён; после UI-итераций
   достаточно заменить комментарий на три изображения и перезапустить пайплайн.

---

## 5. Статус и вопросы к Архитектору

### Что закрыто
- [x] `prepare_media_assets.py` расширен под 5 пластин (TrueColor WebP).
- [x] 5/5 пластин `SOURCE_REAL`, `RGB`, `1600 px`, бюджет соблюдён.
- [x] Апгрейд баннеров M1 `P → RGB`, удаление старых `.png`.
- [x] `github_social_preview` → TrueColor JPEG `1280×640`.
- [x] README: Mermaid удалён, Plate I–V интегрированы, UI/аудио-слоты сохранены.
- [x] `docs/RELEASE_CHECKLIST.md`: M2 JSON + пункт PDF-мануала.
- [x] JSON-телеметрия и отчёт M2.

### Что нужно утвердить / заменить перед `v1.0.0`
1. **Финальные UI-скриншоты.** Три изображения в слоте *Pedal Showcase*.
2. **Аудио-демо.** Рендеры Amp-in-the-Loop для блока Audio Demos.
3. **`Glitch_Knight_Codex_Manual.pdf`.** Вёрстка на базе пяти пластин и
   финальных UI-скриншотов; вложить в NSIS Setup и Portable ZIP на релизе.
4. **URL репозитория.** Если организация/имя репозитория отличаются от
   `FEDOROV/GlitchKnight` — заменить по чеклисту M1.

### Риски
- `plate_3_five_orders.webp` — самый близкий к бюджету файл; при будущей замене
  арта пайплайн автоматически опустит quality до `88`, но чёткость мелких
  подписей нужно проверять численно/визуально на коллаже.
- WebP требует поддержки в браузере/клиенте GitHub — современные браузеры
  поддерживают; JPEG social preview остаётся универсальным.

# DEPLOY VST3 — Glitch Knight (Windows x64)

Проверенная и утверждённая схема деплоя. **Именно эта папка используется Ableton Live 11.**

## Куда ставить

```text
C:\Program Files\Common Files\VST3\GlitchKnight.vst3
```

Внутри бандла:

```text
GlitchKnight.vst3\
└─ Contents\
   └─ x86_64-win\
      └─ GlitchKnight.vst3   ← сам модуль, ~8 MB
```

Рядом лежат остальные плагины, включая `VOLANO.vst3`, — Ableton уже сканирует эту
системную папку, поэтому отдельно настраивать Custom Folder не нужно.

## Почему не per-user

Вариант `C:\Users\<user>\AppData\Local\Programs\Common\VST3\` формально является
стандартной VST3-папкой, но **Ableton Live 11 на этой машине её не подхватил**.
Проверенный рабочий путь — только системный `C:\Program Files\Common Files\VST3`.

## Требования

1. `build_win/` уже собран (VST3 + Standalone).
2. **Ableton Live закрыт** — иначе Windows держит DLL и деплой/замена не пройдут.
3. Для записи в `Program Files` нужен **UAC-повышенный** PowerShell.

## Способ 1 — скрипт (рекомендуется)

```bash
cd /home/maxim/projects/sandbox/vst_glitch_knight
bash src/scripts/deploy_vst3.sh --system
```

Скрипт:
- проверяет, что Ableton не запущен;
- вызывает PowerShell с `-Verb RunAs` (появится UAC — нажать **«Да»**);
- копирует бандл в `C:\Program Files\Common Files\VST3\GlitchKnight.vst3`;
- переименовывает внутренний модуль в `GlitchKnight.vst3`;
- сверяет MD5 source/dest и печатает результат.

## Способ 2 — вручную (если UAC недоступен)

1. Закрыть Ableton Live.
2. Запустить **PowerShell от имени администратора**.
3. Выполнить:

```powershell
$src  = '\\wsl.localhost\Ubuntu-22.04\home\maxim\projects\sandbox\vst_glitch_knight\build_win\GlitchKnight_artefacts\Release\VST3\Glitch Knight.vst3'
$dest = 'C:\Program Files\Common Files\VST3\GlitchKnight.vst3'

if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
New-Item -ItemType Directory -Path "$dest\Contents\x86_64-win" -Force | Out-Null
Copy-Item "$src\Contents\x86_64-win\Glitch Knight.vst3" `
          "$dest\Contents\x86_64-win\GlitchKnight.vst3" -Force
```

> Имя дистрибутива WSL может отличаться (`Ubuntu-22.04`). Точный UNC-путь:
> `wslpath -w "<путь>"` в WSL.

## Проверка после деплоя

```bash
ls -lh "/mnt/c/Program Files/Common Files/VST3/GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3"
md5sum "build_win/GlitchKnight_artefacts/Release/VST3/Glitch Knight.vst3/Contents/x86_64-win/Glitch Knight.vst3" \
       "/mnt/c/Program Files/Common Files/VST3/GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3"
```

MD5 должны совпасть.

## Открыть в Ableton Live 11

1. Запустить Ableton Live.
2. `Preferences` → `Plug-Ins` (`Ctrl + ,`).
3. Включить **Use VST3 Plug-In System Folders**.
4. Нажать **Rescan Plug-Ins**.
5. В браузере: `Plug-Ins` → `VST3` → **FEDOROV** → **Glitch Knight**
   (или найти поиском «Glitch Knight»).
6. Перетащить на аудио-дорожку. Плагин принимает Mono и Stereo.

## Troubleshooting

| Симптом | Причина / решение |
| :--- | :--- |
| `mkdir: Permission denied` | Нет прав на `Program Files` — использовать `--system` (UAC) или PowerShell от админа. |
| Плагин не появился после Rescan | Перезапустить Ableton: Live иногда обновляет список только при старте. |
| Плагин виден дважды | Удалить per-user копию `C:\Users\maxik\AppData\Local\Programs\Common\VST3\GlitchKnight.vst3`. |
| Бандл не заменяется | Ableton/Windows держит DLL — закрыть DAW и повторить. |
| Нет `moduleinfo.json` | Осознанный fallback (`VST3_AUTO_MANIFEST FALSE`). Модуль и экспорты валидны; при необходимости manifest генерируется отдельно. |
| Нет звука/эффекта | Итерация 1B — намеренный pass-through. DSP появится в следующих итерациях. |

## Дополнительно: Standalone

Standalone-сборка лежит в WSL:

```text
build_win/GlitchKnight_artefacts/Release/Standalone/Glitch Knight.exe
```

На Windows она не деплоится автоматически. При необходимости скопировать `.exe`
в удобную папку Windows.

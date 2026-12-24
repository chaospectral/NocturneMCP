Nocturne + MusicAI — установка на новый компьютер
=============================================

1. Распакуйте Nocturne_Setup.zip в любую временную папку (например, в Загрузки).
2. Дважды щёлкните install.cmd. Одна команда для консоли:
       install.cmd
   Установщик спросит папку (по умолчанию D:\Tools, если есть диск D, иначе C:\Tools).
   Без вопросов:  install.cmd -InstallRoot D:\Tools -Yes
   Только проверка, ничего не меняя:  install.cmd -DryRun

Что ставится, если этого ещё нет (официальные источники):
  - Python 3.12 и Git (winget);
  - Nocturne (папка <корень>\NocturneMCP) — окружение Python, конфигурация, тесты;
  - MusicAI (папка <корень>\MusicAI) — окружения MusicAI и NeoCP (мост к открытому проекту Cubase), loopMIDI, FFmpeg, каталог инструментов;
  - плагины Claude nocturne.plugin и musicai.plugin с путями этой установки (папка <корень>\Claude_Plugins).

Во время установки:
  - Windows может спросить разрешение администратора (Git, loopMIDI, Visual C++).
  - Cubase установщик не меняет. Лучше, чтобы он был закрыт.

После установки:
  1. Установите плагины из папки Claude_Plugins в приложении Claude так же, как ставили их раньше.
     Не хотите плагины — запустите  install.cmd -RegisterClaudeDesktop  (пропишет серверы в настройки Claude Desktop).
  2. Перезапустите приложение Claude.

Не входит в комплект: коммерческие плагины VST (Falcon, Groove Agent, Omnisphere, Eventide, Plugin Alliance, Scaler и др.),
Cubase, шаблон FROZEN CATHEDRAL, рабочие проекты и память Nocturne.

Установка RMIM, если она есть, не меняется: у Nocturne своя папка, своё имя сервера и свои настройки.

Повторный запуск безопасен: код обновится, рабочие папки (workspace, проекты, журналы, .venv) сохранятся.
Журнал установки: %TEMP%\Nocturne_Setup_*.log, отчёт: <корень>\NocturneMCP_Setup_report_*.json.
Пересобрать этот архив с установленного компьютера: <корень>\NocturneMCP\setup\package\make_setup.cmd

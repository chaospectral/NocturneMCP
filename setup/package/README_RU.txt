RMIM + MusicAI — установка на новый компьютер
=============================================

1. Распакуйте RMIM_Setup.zip в любую временную папку (например, в Загрузки).
2. Дважды щёлкните install.cmd. Одна команда для консоли:
       install.cmd
   Установщик спросит папку (по умолчанию D:\Tools, если есть диск D, иначе C:\Tools).
   Без вопросов:  install.cmd -InstallRoot D:\Tools -Yes
   Только проверка, ничего не меняя:  install.cmd -DryRun

Что ставится, если этого ещё нет (официальные источники):
  - Python 3.12 и Git (winget);
  - REAPER (winget Cockos.REAPER) — лицензию REAPER вводите сами;
  - SWS Extension 2.14.0.7 (официальный установщик с github.com/reaper-oss/sws);
  - reaper-daemon (github.com/wretcher207/reaper-daemon, проверенная версия) с автозагрузкой в REAPER;
  - RMIM (папка <корень>\RMIM) — окружение Python, конфигурация, JSFX, тесты;
  - MusicAI (папка <корень>\MusicAI) — окружения MusicAI и NeoCP, loopMIDI, FFmpeg, каталог инструментов;
  - плагины Claude rmim.plugin и musicai.plugin с путями этой установки (папка <корень>\Claude_Plugins).

Во время установки:
  - Windows может спросить разрешение администратора (REAPER, Git, loopMIDI, Visual C++).
  - Если REAPER запускается впервые, установщик откроет его один раз: закройте его, когда откроется.
  - Перед установкой SWS и моста REAPER должен быть закрыт — установщик подождёт.

После установки:
  1. Установите плагины из папки Claude_Plugins в приложении Claude так же, как ставили их раньше.
     Не хотите плагины — запустите  install.cmd -RegisterClaudeDesktop  (пропишет серверы в настройки Claude Desktop).
  2. Перезапустите приложение Claude.

Не входит в комплект: коммерческие плагины VST (Falcon, Groove Agent, Omnisphere, Eventide, Plugin Alliance, Scaler и др.),
Cubase, шаблон FROZEN CATHEDRAL, рабочие проекты и память RMIM.

Разрешения моста reaper-daemon по умолчанию — как на исходном компьютере: скрипты RMIM, рендер, сохранение проекта,
запись настроек REAPER. Только рендер и скрипты:  install.cmd -SafeGates

Повторный запуск безопасен: код обновится, рабочие папки (workspace, проекты, журналы, .venv) сохранятся.
Журнал установки: %TEMP%\RMIM_Setup_*.log, отчёт: <корень>\RMIM_Setup_report_*.json.
Пересобрать этот архив с установленного компьютера: <корень>\RMIM\setup\package\make_setup.cmd

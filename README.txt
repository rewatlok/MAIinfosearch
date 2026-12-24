Информационный поиск — Дмитрий Елисеев, М8О-403Б-23
Windows x64: Python 3.13, Visual Studio с компилятором C++ и Windows SDK.
Из корня проекта в PowerShell:
powershell -ExecutionPolicy Bypass -File .\run.ps1 -m pip install -r robot\requirements.txt
powershell -ExecutionPolicy Bypass -File .\run.ps1

Одна работа: tests\<папка>\SCRIPT
Корпус лежит в corpus\docs, индекс лежит в idx.
Построение индекса: bin\index.exe corpus\docs idx
Запросы в терминале: chcp 65001
bin\search.exe idx
Запрос вводится после >, выход — точка.
Формат индекса: FORMAT.txt

# Робот

Тесты: `tests\02-robot\SCRIPT`
Две страницы: `powershell -ExecutionPolicy Bypass -File .\run.ps1 robot/robot.py robot/sample.yaml`
Обход Хроноса: `powershell -ExecutionPolicy Bypass -File .\run.ps1 robot/robot.py robot/hrono.yaml`
Замеры: `measurements.tsv`
Сырой HTML второго источника пишется в базу из `robot/hrono.yaml`.
Полная база обхода лежит в `C:\Users\rewat\AppData\Local\Temp\mai-ir-hrono\hrono.sqlite3` и в проект не копируется: её размер около 1,5 ГБ.
Тексты корпуса из этой базы собирает `tools/export_hrono.py`.

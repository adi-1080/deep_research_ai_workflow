@echo off

echo Creating logs directory...
mkdir logs

echo Initializing uv Python project...
uv init

echo Installing dependencies: crewai, open-interpreter, python-dotenv, selenium, playwright, requests...
uv add crewai open-interpreter python-dotenv selenium playwright requests

echo Installing playwright browsers...
uv run playwright install

echo Setup Complete!

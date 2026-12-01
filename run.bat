@echo off
pip install -r requirements.txt
python prepare.py
python civicdigest.py
pause

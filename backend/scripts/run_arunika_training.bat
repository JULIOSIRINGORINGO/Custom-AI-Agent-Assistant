@echo off
cd /d d:\AI-CHATBOARD\backend
echo [%%DATE%% %%TIME%%] Memulai proses sinkronisasi dan training otomatis... >> scripts/training_log.txt
python scripts/train_pipeline.py >> scripts/training_log.txt 2>&1
echo [%%DATE%% %%TIME%%] Proses selesai. >> scripts/training_log.txt
echo ================================================================== >> scripts/training_log.txt

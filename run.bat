@echo off
TITLE ScholarAgent — Full Run
echo.
echo ==========================================
echo  ScholarAgent — End-to-End Run
echo ==========================================
echo.
echo [1/3] Running crawl pipeline (India, seed mode, 3 universities)...
echo       This uses Ollama. Make sure Ollama is running.
echo.
python main.py --country India --mode seed --max-unis 3
echo.
echo [2/3] Starting FastAPI server on port 18000...
start "ScholarAgent API" python -m uvicorn api.server:app --host 127.0.0.1 --port 18000
timeout /t 3 >nul

echo.
echo [3/3] Starting Streamlit dashboard on port 18501...
echo       Opening browser at http://localhost:18501
echo.
start "ScholarAgent Dashboard" python -m streamlit run dashboard\streamlit_app.py --server.port 18501
timeout /t 4 >nul
start http://localhost:18501

echo.
echo ==========================================
echo  All services started!
echo  Dashboard: http://localhost:18501
echo  API:       http://localhost:18000/docs
echo ==========================================
pause

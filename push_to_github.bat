@echo off
TITLE FacultyGraph — Push to GitHub
echo.
echo ==========================================
echo  FacultyGraph — GitHub Push
echo ==========================================
echo.

cd /d C:\Users\Administrator\Desktop\FacultyGraph

echo [1/6] Initializing git...
git init

echo [2/6] Configuring git user...
git config user.name "prapti1109"
git config user.email "prapti1109@users.noreply.github.com"

echo [3/6] Staging all files...
git add .

echo [4/6] Verifying .env is excluded...
git status

echo [5/6] Creating commit...
git commit -m "feat: FacultyGraph - Global autonomous faculty intelligence system

Multi-agent LangGraph pipeline: discover navigate extract validate embed store
Country-configurable: India USA UK Australia World and more
LLM-powered navigation via Ollama llama3.1:8b
Hybrid extraction: rule-based plus LLM qwen2.5:7b
PhD qualifier with semantic reasoning
SQLite + ChromaDB - no Docker required
FastAPI semantic search API
Streamlit dashboard with live metrics and one-click crawl
demo.py single-command end-to-end demo"

echo [6/6] Pushing to GitHub...
git remote remove origin 2>nul
git remote add origin https://github.com/prapti1109/FacultyGraph.git
git branch -M main
git push -u origin main

echo.
echo ==========================================
echo  Done! Check: https://github.com/prapti1109/FacultyGraph
echo ==========================================
pause

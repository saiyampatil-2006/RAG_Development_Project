@echo off
echo =========================================================
echo   DEPLOYING ASK MY DOCS RAG TO HUGGING FACE SPACES
echo   Username: saiyampatil
echo   Space: ask-my-docs-rag
echo =========================================================
echo.

cd /d "%~dp0"

echo [*] Initializing Git repository...
git init
git config user.name "saiyampatil"
git config user.email "saiyampatil@users.noreply.huggingface.co"

echo [*] Staging all files...
git add .

echo [*] Creating commit...
git commit -m "Deploy Enterprise Production RAG System to Hugging Face"

echo [*] Adding Hugging Face remote...
git remote remove hf 2>nul
git remote add hf https://huggingface.co/spaces/saiyampatil/ask-my-docs-rag

echo.
echo [*] Pushing to Hugging Face Spaces...
echo [!] Note: If prompted, enter your Hugging Face Access Token as your password.
echo.
git push -u hf main --force

echo.
echo =========================================================
echo   SUCCESS! Your 24/7 Resume URL will be live at:
echo   https://saiyampatil-ask-my-docs-rag.hf.space
echo =========================================================
pause

# Uses the environment in the repository root, which README.md sets up.
& "$PSScriptRoot\..\.venv\Scripts\streamlit.exe" run "$PSScriptRoot\app.py" --server.port=8000

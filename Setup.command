#!/bin/bash
cd "$(dirname "$0")" || exit 1
PYTHON="${JOBSEARCH_PYTHON:-python3}"
"$PYTHON" -m pip install -r requirements.txt || exit 1
"$PYTHON" -c 'import tkinter; print("Tkinter available")' || echo 'Tkinter missing: install a Python distribution with Tk support.'
"$PYTHON" search_jobs.py --self-test
read -r -p 'Press Return to close.'

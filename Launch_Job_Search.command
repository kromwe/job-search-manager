#!/bin/bash
cd "$(dirname "$0")" || exit 1
PYTHON="${JOBSEARCH_PYTHON:-python3}"
if ! "$PYTHON" -c 'import tkinter, pandas, requests, bs4, jobspy' >/dev/null 2>&1; then
  echo 'Missing dependencies or Tkinter. Run Setup.command first.'
  read -r -p 'Press Return to close.'
  exit 1
fi
exec "$PYTHON" job_search_gui.py

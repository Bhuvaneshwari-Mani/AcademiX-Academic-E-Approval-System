# AcademiX

AcademiX is a Django-based academic e-approval system for managing student submissions and staff reviews.

## Requirements

- Python 3.10 or newer
- pip

## Run locally on Windows

From the project directory, open PowerShell and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/ in your browser. The SQLite database is created locally and is intentionally not tracked by Git.

## Configuration

The local defaults are for development only. Before deploying, set `DJANGO_SECRET_KEY` to a new, private random value, set `DJANGO_DEBUG` to `False`, and set `DJANGO_ALLOWED_HOSTS` to a comma-separated list of the site's hostnames. Do not commit secrets, local databases, or student-uploaded files.

## Publish to GitHub

Install Git for Windows, then create an empty repository on GitHub. From PowerShell in this project folder, run:

```powershell
git init
git add .
git status --short
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Review the `git status` output before committing to confirm `db.sqlite3`, `media/`, and any `.env` file are not staged. Replace the remote URL with the repository URL shown by GitHub.# AcademiX-Academic-E-Approval-System
AcademiX – A Python Full-Stack Academic E-Approval System that simplifies academic workflows between students and faculty. It enables assignment and project submissions, seminar approvals, real-time status tracking, faculty feedback, marks management, and academic progress monitoring through a centralized dashboard.

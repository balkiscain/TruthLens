"""TEMP helper: write backend/.env.example and backend/.gitignore (dotfiles)."""
from pathlib import Path

env_example = """\
# TruthLens backend configuration
# Copy this file to .env and adjust values as needed.
# All values are optional; defaults live in app/config.py. Do not put secrets here.

# Enable debug mode (bool)
DEBUG=false

# Maximum accepted text length for /api/analyze (characters, int)
MAX_TEXT_LENGTH=10000

# Comma-separated list of allowed CORS origins (React frontend)
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
"""

gitignore = """\
__pycache__/
*.py[cod]
.pytest_cache/
.venv/
venv/
.env
"""

backend = Path("backend")
(backend / ".env.example").write_text(env_example, encoding="utf-8")
(backend / ".gitignore").write_text(gitignore, encoding="utf-8")
print("written:", sorted(p.name for p in backend.iterdir() if p.name.startswith(".")))

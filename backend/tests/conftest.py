import os

# Keep a developer's real backend/.env (and its API key) out of the test run.
os.environ.setdefault("FORGE_NO_DOTENV", "1")

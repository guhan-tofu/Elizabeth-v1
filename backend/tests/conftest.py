import os

from app.config import Settings

# Tests never call real services and never read a developer's backend/.env:
# settings come only from these placeholders and what each test passes in.
Settings.model_config["env_file"] = None
for key in [k for k in os.environ if k.startswith(("ANILIST_", "TOKEN_ENCRYPTION", "DATABASE_URL"))]:
    del os.environ[key]
os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("LINKUP_API_KEY", "test-key")

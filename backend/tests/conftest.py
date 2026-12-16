import os

# Tests never call real services; config just needs non-empty keys.
os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("LINKUP_API_KEY", "test-key")

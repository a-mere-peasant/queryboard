from __future__ import annotations

import json
import os

os.environ.setdefault("OPENAI_API_KEY", "test")

from app.main import app

print(json.dumps(app.openapi(), indent=2, sort_keys=True))

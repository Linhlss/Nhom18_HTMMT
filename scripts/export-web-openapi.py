#!/usr/bin/env python3
"""Export the HTTP contract without VM, credentials, worker or persistent user data."""
import json
from pathlib import Path
import sys
import tempfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.web.api import Settings, create_app

with tempfile.TemporaryDirectory() as directory:
    base = Path(directory)
    app = create_app(Settings(base / 'catalog.sqlite', base / 'worker.sock', base / 'runs', 'schema-generation-placeholder-only'))
    output = ROOT / 'backend/openapi.json'
    output.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + '\n')
    print(output)

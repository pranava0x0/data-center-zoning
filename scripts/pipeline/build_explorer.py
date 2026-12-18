"""Build a standalone feature comparison viewer with COMPASS-inspired controls."""
import json
from pathlib import Path

R = Path(__file__).resolve().parents[2]


def render(features, research):
    template = (R / 'templates/explorer.html').read_text()
    return template.replace('@@FEATURES@@', json.dumps(features, ensure_ascii=False).replace('<', '\\u003c')).replace('@@RESEARCH@@', json.dumps(research, ensure_ascii=False).replace('<', '\\u003c'))

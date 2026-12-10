"""Trazabilidad documental de la entrega final y coherencia de su identificación."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from lumina import __version__
from lumina.settings import APP_EDITION
from scripts.empaquetar import BUNDLE_IDENTIFIER

ROOT = Path(__file__).resolve().parent.parent


def test_validacion_final_contiene_todos_los_criterios_literales_y_tests_existentes() -> None:
    validation = (ROOT / 'docs' / 'validacion-final.md').read_text(encoding='utf-8')
    criteria: dict[str, str] = {}
    for sprint in range(1, 5):
        source = (ROOT / 'docs' / f'sprint-{sprint}.md').read_text(encoding='utf-8')
        for line in source.splitlines():
            if line.startswith('| **H'):
                code = re.search(r'H\d\.\d', line)
                literal = re.search('«([^»]+)»', line)
                assert code is not None and literal is not None
                criteria[code[0]] = literal[0]
    assert len(criteria) == 15
    for criterion_code, literal_text in criteria.items():
        assert f'| **{criterion_code}** | {literal_text} |' in validation
    known = {
        node.name for path in (ROOT / 'tests').glob('test_*.py') for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    for name in ('validacion-final.md', 'sprint-4.md'):
        text = (ROOT / 'docs' / name).read_text(encoding='utf-8')
        assert set(re.findall(r'`(test_\w+)`', text)) <= known


def test_identificacion_y_enlaces_de_documentacion_final() -> None:
    assert APP_EDITION == 'Lumina Sprint 4'
    assert BUNDLE_IDENTIFIER == 'es.lumina.sprint4'
    assert __version__ == '0.4.0'
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    links = set(re.findall(r'\]\((docs/[^)#]+\.md)', readme))
    assert links == {str(path.relative_to(ROOT)) for path in (ROOT / 'docs').glob('*.md')}
    assert 'version = "0.4.0"' in (ROOT / 'pyproject.toml').read_text(encoding='utf-8')

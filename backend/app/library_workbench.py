"""Owner-scoped, source-bound book recipe choices and reference browsing."""
import hashlib
import json
from pathlib import Path

from app.knowledge import DomainError
from app.ontology_bridge import DEFAULT_VAULT_ROOT
from app.recipe_import import RecipeSnapshot


def load_workbench(vault_root: Path, owner_id: str):
    root = vault_root / 'Culinary-Knowledge'
    if not root.is_dir():
        root = DEFAULT_VAULT_ROOT / 'Culinary-Knowledge'
    path = root / '09_Sources/Full-Books/library-workbench.json'
    if not path.exists():
        return root, {'owner_id': owner_id, 'recipes': [], 'tips': [], 'affinities': [], 'books': []}
    data = json.loads(path.read_text(encoding='utf-8'))
    if data['owner_id'] != owner_id:
        raise DomainError('NOT_FOUND', 'Library was not found', 404)
    return root, data


def recipe_choice(vault_root, owner_id, recipe_id):
    root, data = load_workbench(vault_root, owner_id)
    item = next((r for r in data['recipes'] if r['snapshot']['id'] == recipe_id), None)
    if item is None:
        raise DomainError('NOT_FOUND', 'Recipe was not found', 404)
    snapshot = RecipeSnapshot.model_validate(item['snapshot'])
    source = item['source_path']
    path = (root / source).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        raise DomainError('INVALID_PATH', 'Invalid recipe source', 422) from None
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != snapshot.book_source.source_node_sha256:
        raise DomainError('SOURCE_CONFLICT', 'מקור המתכון השתנה. נדרשת בדיקת הגרסה לפני צירוף למנה.', 409)
    return snapshot

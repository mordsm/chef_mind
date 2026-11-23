"""Bounded read-only access to explicitly approved culinary notes in LLM Wiki."""
import hashlib
import re
from pathlib import Path

import yaml


def _inside(root, relative):
    candidate = (root / relative).resolve()
    return candidate if candidate.is_relative_to(root) else None


def _text(path, limit=131072):
    if not path or not path.is_file() or path.stat().st_size > limit:
        return None
    return path.read_text(encoding='utf-8')


def search_shared_wiki(configured_root, query, limit=4):
    if not configured_root:
        return {'status': 'TOOL_UNAVAILABLE', 'items': [], 'reason': 'LLM Wiki root is not configured.'}
    root = Path(configured_root).resolve()
    try:
        index = _text(_inside(root, 'wiki/index.md')) or _text(_inside(root, 'INDEX.md'))
        if not index or 'shared/index' not in index.casefold():
            return {'status': 'TOOL_UNAVAILABLE', 'items': [], 'reason': 'The required root index or shared index link is missing.'}
        shared_index = _text(_inside(root, 'shared/index.md'))
        if not shared_index:
            return {'status': 'TOOL_UNAVAILABLE', 'items': [], 'reason': 'The shared index is missing.'}
        terms = [term.casefold() for term in re.findall(r'[\w]+', query) if len(term) >= 2]
        links = re.findall(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', shared_index)
        candidates = []
        for target, label in links:
            if not target.startswith('shared/') or not terms:
                continue
            if not any(term in (target + ' ' + label).casefold() for term in terms):
                continue
            path = _inside(root, target + ('' if target.endswith('.md') else '.md'))
            shared_root = _inside(root, 'shared')
            if path and shared_root and path.is_relative_to(shared_root) and path not in candidates:
                candidates.append(path)
        items = []
        for path in candidates[:min(limit, 4)]:
            note = _text(path)
            if not note or not note.startswith('---\n'):
                continue
            parts = note.split('---\n', 2)
            if len(parts) != 3:
                continue
            metadata = yaml.safe_load(parts[1])
            if not isinstance(metadata, dict):
                continue
            domains = metadata.get('domain', [])
            domains = [domains] if isinstance(domains, str) else domains
            sources = metadata.get('sources', [])
            digest = metadata.get('sha256', '')
            if (not isinstance(domains, list) or 'culinary' not in domains
                    or metadata.get('shared') is not True or metadata.get('share_policy') != 'allowed'
                    or metadata.get('approval_status') != 'APPROVED'
                    or metadata.get('verification_status') != 'VERIFIED'
                    or not isinstance(sources, list) or len(sources) != 1 or not isinstance(sources[0], str)
                    or not re.fullmatch(r'[0-9a-f]{64}', str(digest))):
                continue
            source = _inside(root, sources[0])
            raw_root = _inside(root, 'raw')
            private_root = _inside(root, 'raw/personal')
            if (not source or not raw_root or not source.is_relative_to(raw_root)
                    or (private_root and source.is_relative_to(private_root))
                    or not source.is_file() or source.stat().st_size > 10485760):
                continue
            if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                continue
            items.append({'id': metadata.get('id', path.stem), 'title': metadata.get('title', path.stem),
                          'text': parts[2].strip(), 'note_path': path.relative_to(root).as_posix(),
                          'source_path': source.relative_to(root).as_posix(), 'source_sha256': digest})
        return {'status': 'OK', 'items': items, 'candidate_limit': 4,
                'note': 'Only explicitly approved, verified shared culinary notes with verified raw provenance are returned.'}
    except (OSError, UnicodeError, yaml.YAMLError):
        return {'status': 'TOOL_UNAVAILABLE', 'items': [], 'reason': 'The wiki index or a referenced file could not be read.'}

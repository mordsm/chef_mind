"""Activate the exact 16-tip batch explicitly approved by the owner in chat."""
import hashlib
import json
from datetime import UTC, datetime

import yaml
from ingest_mcgee_keys import DEST, VAULT, note


def activate():
    approval_path = DEST / 'mcgee-keys-approval.json'
    if approval_path.exists():
        raise ValueError('Batch already has an approval record')
    pending_path = DEST / 'mcgee-keys-pending-manifest.json'
    pending = json.loads(pending_path.read_text(encoding='utf-8'))
    records = pending['records']
    if pending['status'] != 'PENDING_HUMAN_APPROVAL' or len(records) != 16:
        raise ValueError('Unexpected approval batch')
    originals = []
    for record in records:
        path = VAULT / record['path']
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != record['sha256']:
            raise ValueError(f'Changed since review: {record["id"]}')
        _, frontmatter, body = raw.decode('utf-8').split('---', 2)
        meta = yaml.safe_load(frontmatter)
        if meta.get('human_review_status') != 'PENDING' or meta['id'] != record['id']:
            raise ValueError('Unexpected review status')
        originals.append((path, meta, body.lstrip(), record))
    timestamp = datetime.now(UTC).isoformat()
    approved = []
    for path, meta, body, record in originals:
        meta.update(human_review_status='APPROVED', human_approved_at=timestamp,
                    human_approval_reference='mcgee-keys-approval.json',
                    human_approval_scope='EXPLANATION_ONLY')
        note(path, meta, body)
        approved.append({**record, 'reviewed_sha256': record['sha256'],
                         'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest_path = DEST / 'reviewed-manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['records'] = [r for r in manifest['records'] if not r['id'].startswith('EVD-MCGEE-KEYS-')] + approved
    approval = {'status': 'APPROVED', 'approved_at': timestamp, 'approved_by': 'human_owner',
                'approval_channel': 'explicit_user_message_in_chat',
                'approval_text': '1. מאשר את כולם', 'scope': '16_EXPLANATORY_TIPS_ONLY',
                'records': approved}
    approval_path.write_text(json.dumps(approval, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    pending.update(status='APPROVED', approval_reference=approval_path.name)
    pending_path.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding='utf-8')
    index = DEST / 'McGee-Keys-Practical-Tips.md'
    text = index.read_text(encoding='utf-8')
    start = text.index('# טיפים הממתינים לאישורך')
    end = text.index('## 1.', start)
    text = text[:start] + '# טיפים שאושרו לשימוש כהסברים\n\n' + (
        'כל 16 הטיפים אושרו במפורש על ידי בעל המערכת בשיחה: ״מאשר את כולם״. '
        'האישור מתייחס לגרסאות המתועדות ב־mcgee-keys-approval.json ומאפשר הסברים מותאמים בלבד. '
        'אין בכך אישור לכל הספר או הפיכת הטיפים לספי בטיחות.\n\n') + text[end:]
    index.write_text(text, encoding='utf-8')
    print('Activated 16 explicitly owner-approved explanatory tips')


if __name__ == '__main__':
    activate()

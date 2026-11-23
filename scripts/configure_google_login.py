"""Import a locally downloaded Google Web OAuth client without printing secrets."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def configure(path, env_path=ROOT / '.env'):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    web = data.get('web', {})
    client_id, secret = web.get('client_id', ''), web.get('client_secret', '')
    if not client_id.endswith('.apps.googleusercontent.com') or len(secret) < 8:
        raise ValueError('Choose the downloaded OAuth client JSON for a Web application')
    text = env_path.read_text(encoding='utf-8-sig')
    redirect = next((line.partition('=')[2].strip().strip('"\'') for line in text.splitlines()
                     if line.startswith('CHEF_GOOGLE_REDIRECT_URI=')), '')
    if not redirect or redirect not in web.get('redirect_uris', []):
        raise ValueError('Register the configured CHEF_GOOGLE_REDIRECT_URI on this Google OAuth client first')
    values = {'CHEF_GOOGLE_CLIENT_ID': client_id, 'CHEF_GOOGLE_CLIENT_SECRET': secret}
    for key, value in values.items():
        lines = [line for line in text.splitlines() if not line.startswith(key + '=')]
        text = '\n'.join(lines) + '\n' + key + '=' + json.dumps(value) + '\n'
    env_path.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    configure(args.file)
    print('Google OAuth client imported into the local .env. Restart Chef Mind to enable Google login.')

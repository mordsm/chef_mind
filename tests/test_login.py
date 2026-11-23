import base64
import json
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from app.db import CookingRecord
from app.login import COOKIE, digest, verified_google_claims
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from sqlalchemy import select


def test_remember_restore_expiry_and_logout(env):
    client = env['client']
    assert client.get('/v1/session').status_code == 401
    assert client.post('/v1/auth/remember').status_code == 401
    response = client.post('/v1/auth/remember', headers=env['headers'])
    assert response.status_code == 200
    assert 'HttpOnly' in response.headers['set-cookie']
    assert 'Max-Age=5184000' in response.headers['set-cookie']
    value = client.cookies.get(COOKIE)
    assert client.get('/v1/session').json()['user_id'] == 'owner'
    assert client.post('/v1/auth/remember', headers={'Origin': 'https://attacker.example'}).status_code == 403
    assert client.post('/v1/auth/logout', headers={'Origin': 'https://attacker.example'}).status_code == 403
    assert client.post('/v1/auth/logout').status_code == 200
    assert client.get('/v1/session').status_code == 401
    client.cookies.set(COOKIE, value)
    assert client.get('/v1/session').status_code == 401
    client.cookies.clear()
    client.post('/v1/auth/remember', headers=env['headers'])
    value = client.cookies.get(COOKIE)
    from sqlalchemy.orm import Session
    with Session(env['engine']) as session:
        record = session.scalar(select(CookingRecord).where(CookingRecord.cooking_id == 'login_' + digest(value)))
        assert value not in json.dumps(record.state)
        record.state = {**record.state, 'expires_at': time.time() - 1}
        session.commit()
    assert client.get('/v1/session').status_code == 401


def test_cookie_preserves_cook_role_and_rejects_cross_origin_mutations(env):
    client = env['client']
    response = client.post('/v1/auth/remember', headers={**env['cook'], 'Origin': 'http://127.0.0.1:8800'})
    assert response.status_code == 200
    assert client.get('/v1/session').json()['role'] == 'cook'
    assert client.post('/v1/coach/events', json={'action': 'start_custom', 'dish_title': 'סלט'},
                       headers={'Origin': 'https://evil.example'}).status_code == 403
    env['app'].state.settings.api_keys = {}
    assert client.get('/v1/session').status_code == 401


def b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip('=')


def google_token(settings, expected_nonce, **changes):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = private.public_key().public_numbers()
    key = {'kid': 'test-key', 'kty': 'RSA', 'n': b64(public.n.to_bytes(256, 'big')),
           'e': b64(public.e.to_bytes(3, 'big'))}
    claims = {'aud': settings.google_client_id, 'iss': 'https://accounts.google.com',
              'sub': 'google-subject-123', 'email': 'owner@example.com', 'email_verified': True,
              'nonce': expected_nonce, 'iat': time.time(), 'exp': time.time() + 300, **changes}
    payload = b64(json.dumps({'alg': 'RS256', 'kid': key['kid']}).encode()) + '.' + b64(json.dumps(claims).encode())
    token = payload + '.' + b64(private.sign(payload.encode(), padding.PKCS1v15(), hashes.SHA256()))
    return token, key


@pytest.mark.parametrize('changes', [{'aud': 'other-client'}, {'iss': 'https://evil.example'},
                                   {'nonce': 'wrong'}, {'exp': 0}, {'email_verified': False}])
def test_google_signed_token_rejects_wrong_identity_claims(env, changes):
    settings = env['app'].state.settings
    settings.google_client_id = 'chef-client'
    token, key = google_token(settings, 'nonce', **changes)
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={'keys': [key]}))) as client, pytest.raises(ValueError):
        verified_google_claims(token, settings, 'nonce', client)


def test_google_callback_checks_state_signature_account_and_replay(env, monkeypatch):
    client = env['client']
    settings = env['app'].state.settings
    settings.google_client_id = 'chef-client'
    from pydantic import SecretStr
    settings.google_client_secret = SecretStr('test-secret')
    settings.google_redirect_uri = 'http://testserver/v1/auth/google/callback'
    settings.google_accounts = {'owner@example.com': next(iter(settings.api_keys.values()))}
    start = client.get('/v1/auth/google/start', follow_redirects=False)
    query = parse_qs(urlsplit(start.headers['location']).query)
    assert query['scope'] == ['openid email']
    assert query['code_challenge_method'] == ['S256']
    assert client.get('/v1/auth/google/callback?state=wrong&code=code').status_code == 400
    token, key = google_token(settings, query['nonce'][0])
    original = httpx.Client

    def handle(request):
        if request.url.path == '/token':
            return httpx.Response(200, json={'id_token': token})
        return httpx.Response(200, json={'keys': [key]})

    monkeypatch.setattr('app.login.httpx.Client', lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    callback = '/v1/auth/google/callback?state=' + query['state'][0] + '&code=code'
    response = client.get(callback, follow_redirects=False)
    assert response.status_code == 303, response.text
    assert len(response.headers.get_list('set-cookie')) == 2
    assert client.get('/v1/session').json()['user_id'] == 'owner'
    assert client.get(callback, follow_redirects=False).status_code == 400


def test_google_unconfigured_does_not_pretend_to_login(env):
    client = env['client']
    assert client.get('/v1/auth/options').json()['google_configured'] is False
    assert client.get('/v1/auth/google/start').status_code == 503

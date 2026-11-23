"""Owner-approved 60-day browser sessions and restricted Google OIDC login."""
import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi import Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select

from app.config import Principal
from app.db import CookingRecord
from app.knowledge import DomainError
from app.model import tls_context

COOKIE = 'chef_login'
STATE_COOKIE = 'chef_google_state'


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def record_for(session, key, kind):
    return session.scalar(select(CookingRecord).where(CookingRecord.cooking_id == key,
                                                    CookingRecord.state['kind'].as_string() == kind))


def same_origin(request, settings):
    origin = request.headers.get('origin')
    allowed = {str(request.base_url).rstrip('/'), *settings.login_origins}
    google = urlsplit(settings.google_redirect_uri)
    if google.netloc:
        allowed.add(google.scheme + '://' + google.netloc)
    if origin and origin.rstrip('/') not in allowed:
        raise DomainError('FORBIDDEN', 'Cross-site login changes are not allowed', 403)


def cookie_owner(request, session, settings):
    value = request.cookies.get(COOKIE, '')
    if not value or len(value) > 200:
        return None
    record = record_for(session, 'login_' + digest(value), 'browser_login')
    if record is None or record.state['expires_at'] < time.time() or record.state.get('revoked'):
        return None
    owner = Principal.model_validate(record.state['principal'])
    if owner not in [*settings.api_keys.values(), *settings.google_accounts.values()]:
        return None
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        same_origin(request, settings)
    return owner


def issue_cookie(response, request, session, settings, owner):
    value = secrets.token_urlsafe(48)
    session.add(CookingRecord(owner_id=owner.user_id, cooking_id='login_' + digest(value), revision=1,
                             state={'kind': 'browser_login', 'principal': owner.model_dump(),
                                    'expires_at': time.time() + settings.login_days * 86400}, decision={}))
    session.commit()
    secure = request.url.scheme == 'https' or request.headers.get('x-forwarded-proto') == 'https'
    response.set_cookie(COOKIE, value, max_age=settings.login_days * 86400, httponly=True,
                        secure=secure, samesite='lax', path='/')


def decode64(value):
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def verified_google_claims(id_token, settings, nonce, client):
    if not isinstance(id_token, str) or len(id_token) > 20000:
        raise ValueError('Invalid ID token')
    header64, claims64, signature64 = id_token.split('.')
    header, claims = json.loads(decode64(header64)), json.loads(decode64(claims64))
    if header.get('alg') != 'RS256':
        raise ValueError('Unexpected signing algorithm')
    response = client.get('https://www.googleapis.com/oauth2/v3/certs')
    response.raise_for_status()
    key = next(k for k in response.json()['keys'] if k['kid'] == header['kid'] and k['kty'] == 'RSA')
    rsa.RSAPublicNumbers(int.from_bytes(decode64(key['e']), 'big'), int.from_bytes(decode64(key['n']), 'big')).public_key().verify(
        decode64(signature64), (header64 + '.' + claims64).encode(), padding.PKCS1v15(), hashes.SHA256())
    if (claims.get('iss') not in ('accounts.google.com', 'https://accounts.google.com')
            or claims.get('aud') != settings.google_client_id
            or claims.get('azp', settings.google_client_id) != settings.google_client_id
            or not secrets.compare_digest(str(claims.get('nonce', '')), nonce)
            or not isinstance(claims.get('exp'), (int, float)) or claims['exp'] <= time.time()
            or not isinstance(claims.get('iat'), (int, float)) or claims['iat'] > time.time() + 60
            or claims.get('email_verified') is not True or not claims.get('sub')):
        raise ValueError('Invalid identity claims')
    return claims


def install_login_routes(app, settings, db, principal):
    def configured():
        return bool(settings.google_client_id and settings.google_client_secret
                    and settings.google_redirect_uri and settings.google_accounts)

    @app.get('/v1/auth/options')
    def options():
        return {'google_configured': configured(), 'remember_days': settings.login_days}

    @app.post('/v1/auth/remember')
    def remember(request: Request, owner=Depends(principal), session=Depends(db)):
        same_origin(request, settings)
        response = JSONResponse({'user_id': owner.user_id, 'role': owner.role})
        issue_cookie(response, request, session, settings, owner)
        return response

    @app.post('/v1/auth/logout')
    def logout(request: Request, session=Depends(db)):
        same_origin(request, settings)
        value = request.cookies.get(COOKIE, '')
        record = record_for(session, 'login_' + digest(value), 'browser_login') if value else None
        if record:
            record.state = {**record.state, 'revoked': True}
            session.commit()
        response = JSONResponse({'logged_out': True})
        response.delete_cookie(COOKIE, path='/')
        return response

    @app.get('/v1/auth/google/start')
    def start(request: Request, session=Depends(db)):
        if not configured():
            raise DomainError('GOOGLE_NOT_CONFIGURED', 'Google login needs a one-time server configuration', 503)
        state, nonce, verifier = (secrets.token_urlsafe(48) for _ in range(3))
        session.add(CookingRecord(owner_id='auth', cooking_id='oauth_' + digest(state), revision=1,
                                 state={'kind': 'google_login', 'nonce': nonce, 'verifier': verifier,
                                        'expires_at': time.time() + 600}, decision={}))
        session.commit()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        url = 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
            'client_id': settings.google_client_id, 'redirect_uri': settings.google_redirect_uri,
            'response_type': 'code', 'scope': 'openid email', 'state': state, 'nonce': nonce,
            'code_challenge': challenge, 'code_challenge_method': 'S256'})
        response = RedirectResponse(url, status_code=303)
        response.set_cookie(STATE_COOKIE, state, max_age=600, httponly=True, samesite='lax', path='/',
                            secure=request.url.scheme == 'https' or request.headers.get('x-forwarded-proto') == 'https')
        return response

    @app.get('/v1/auth/google/callback')
    def callback(request: Request, state: str = '', code: str = '', session=Depends(db)):
        browser_state = request.cookies.get(STATE_COOKIE, '')
        if not configured() or not state or len(state) > 200 or not browser_state or not secrets.compare_digest(state, browser_state):
            raise DomainError('INVALID_LOGIN', 'Google login expired; start again', 400)
        record = record_for(session, 'oauth_' + digest(state), 'google_login')
        if record is None or record.state['expires_at'] < time.time() or record.state.get('used') or not code or len(code) > 4096:
            raise DomainError('INVALID_LOGIN', 'Google login expired; start again', 400)
        saved = record.state
        record.state = {**saved, 'used': True}
        session.commit()
        try:
            with httpx.Client(verify=tls_context(), trust_env=False, timeout=15) as client:
                response = client.post('https://oauth2.googleapis.com/token', data={
                    'code': code, 'client_id': settings.google_client_id,
                    'client_secret': settings.google_client_secret.get_secret_value(),
                    'redirect_uri': settings.google_redirect_uri, 'grant_type': 'authorization_code',
                    'code_verifier': saved['verifier']})
                response.raise_for_status()
                claims = verified_google_claims(response.json()['id_token'], settings, saved['nonce'], client)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, StopIteration, InvalidSignature):
            raise DomainError('INVALID_LOGIN', 'Google identity could not be verified', 401) from None
        owner = settings.google_accounts.get(str(claims.get('email', '')).casefold())
        if owner is None:
            raise DomainError('FORBIDDEN', 'This Google account is not linked to a kitchen', 403)
        binding_key = 'google_' + digest(claims['sub'])
        binding = record_for(session, binding_key, 'google_identity')
        if binding and binding.owner_id != owner.user_id:
            raise DomainError('FORBIDDEN', 'Google identity belongs to another kitchen', 403)
        if not binding:
            session.add(CookingRecord(owner_id=owner.user_id, cooking_id=binding_key, revision=1,
                                     state={'kind': 'google_identity'}, decision={}))
        response = RedirectResponse('/', status_code=303)
        issue_cookie(response, request, session, settings, owner)
        response.delete_cookie(STATE_COOKIE, path='/')
        return response

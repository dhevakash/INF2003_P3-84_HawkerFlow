"""Browser-cookie sessions coexist with bearer clients and revoke on logout."""
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select

from app.auth import SESSION_COOKIE
from app.config import JWT_SECRET
from app.models import User


def browser_login(client, email='admin@example.test'):
    response = client.post('/api/auth/login',
                           headers={'X-HawkerFlow-Browser-Session': '1'},
                           json={'email': email, 'password': 'TestPass123!'})
    assert response.status_code == 200
    assert 'access_token' not in response.json()
    assert SESSION_COOKIE in response.cookies
    assert 'httponly' in response.headers['set-cookie'].lower()
    assert 'samesite=strict' in response.headers['set-cookie'].lower()
    return response.cookies[SESSION_COOKIE]


def test_cookie_survives_new_request_and_enforces_roles(client):
    browser_login(client, 'buyer@example.test')
    assert client.get('/api/auth/me').json()['role'] == 'customer'
    assert client.get('/api/customers/me').status_code == 200
    assert client.get('/api/accounts').status_code == 403


def test_logout_revokes_cookie_and_prior_bearer_token(client, database):
    token = browser_login(client)
    before = client.get('/api/auth/me').json()
    assert before['role'] == 'admin'
    assert client.post('/api/auth/logout', headers={'Origin': 'http://testserver'}).status_code == 204
    assert SESSION_COOKIE not in client.cookies
    assert client.get('/api/auth/me').status_code == 401
    assert client.get('/api/auth/me', headers={'Authorization': 'Bearer ' + token}).status_code == 401
    with database() as session:
        assert session.scalar(select(User.session_version).where(User.id == before['id'])) == 1


def test_cookie_mutation_requires_same_origin(client, database):
    browser_login(client)
    assert client.post('/api/auth/logout', headers={'Origin': 'https://foreign.example'}).status_code == 403
    assert client.post('/api/auth/logout').status_code == 403
    assert client.get('/api/auth/me').status_code == 200
    with database() as session:
        assert session.get(User, 4).session_version == 0


def test_expired_cookie_is_rejected(client, database):
    with database() as session:
        user = session.get(User, 4)
        claims = {'sub': str(user.id), 'ver': user.session_version,
                  'exp': datetime.now(timezone.utc) - timedelta(seconds=1)}
    client.cookies.set(SESSION_COOKIE, jwt.encode(claims, JWT_SECRET, algorithm='HS256'), path='/api')
    assert client.get('/api/auth/me').status_code == 401


def test_production_cookie_requires_https(client, monkeypatch):
    import app.routes as routes
    monkeypatch.setattr(routes, 'APP_ENV', 'production')
    response = client.post('/api/auth/login', headers={'X-HawkerFlow-Browser-Session': '1'},
                           json={'email': 'admin@example.test', 'password': 'TestPass123!'})
    assert 'secure' in response.headers['set-cookie'].lower()

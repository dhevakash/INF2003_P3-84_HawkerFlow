import app.routes as routes


class ConnectedMongo:
    def command(self, name):
        assert name == 'ping'
        return {'ok': 1}


def test_ready_requires_both_databases(client, monkeypatch):
    monkeypatch.setattr(routes, 'mongo_db', lambda: ConnectedMongo())
    healthy = client.get('/api/ready')
    assert healthy.status_code == 200
    assert healthy.json()['sql'] == healthy.json()['mongo'] == 'connected'

    def fail_mongo():
        raise RuntimeError('private diagnostic must never appear')

    monkeypatch.setattr(routes, 'mongo_db', fail_mongo)
    unavailable = client.get('/api/ready')
    assert unavailable.status_code == 503
    assert unavailable.json()['sql'] == 'connected'
    assert unavailable.json()['mongo'] == 'unavailable'
    assert 'private diagnostic' not in unavailable.text
    legacy = client.get('/api/health')
    assert legacy.status_code == 200
    assert legacy.json()['mongo'] == 'unavailable'


def test_ready_fails_when_sql_is_unavailable(client, monkeypatch):
    monkeypatch.setattr(routes, 'mongo_db', lambda: ConnectedMongo())

    class FailedEngine:
        dialect = type('Dialect', (), {'name': 'sqlite'})()

        def connect(self):
            raise RuntimeError('private SQL diagnostic')

    monkeypatch.setattr(routes, 'engine', FailedEngine())
    response = client.get('/api/ready')
    assert response.status_code == 503
    assert response.json()['sql'] == 'unavailable'
    assert response.json()['mongo'] == 'connected'
    assert 'private SQL diagnostic' not in response.text

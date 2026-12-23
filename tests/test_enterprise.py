from fastapi.testclient import TestClient
from api import app
from enterprise import issue,verify,observe,blocked,incidents
from database import get_connection

def test_expanded_counts():
    with get_connection() as c:
        for table,n in [('products',1000),('customers',500),('orders',3000),('promotions',100)]:
            assert c.execute(f'SELECT count(*) FROM {table}').fetchone()[0]>=n

def test_auth_boundary(monkeypatch):
    monkeypatch.setenv('CEDARTECH_SECURE_MODE','1'); monkeypatch.setenv('CEDARTECH_SESSION_SECRET','x'*40)
    client=TestClient(app); token=issue('C001','customer'); h={'Authorization':'Bearer '+token,'X-Customer-ID':'C001'}
    assert client.get('/inventory/P001').status_code==401
    assert client.get('/inventory/P001',headers=h).status_code==200
    assert client.get('/simulation',headers=h).status_code==403
    assert client.get('/orders/CT-1046',headers={**h,'X-Customer-ID':'C002'}).status_code==403
    assert verify(token+'x') is None

def test_breaker():
    for _ in range(3): observe('test',True)
    assert blocked('test'); observe('test',False); assert not blocked('test')

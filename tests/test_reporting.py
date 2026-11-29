from datetime import date, datetime, timezone
from decimal import Decimal
import pytest
from fastapi import HTTPException
from app.models import Order
from app.reporting import date_bounds
from app.services.sentiment import analyse_text


def auth(client, email='staff@example.test'):
    response = client.post('/api/auth/login', json={'email':email,'password':'TestPass123!'})
    return {'Authorization':'Bearer '+response.json()['access_token']}


def test_date_filters_use_inclusive_singapore_calendar_days():
    start,end=date_bounds(date(2026,11,1),date(2026,11,1),aware=True)
    assert start==datetime(2026,10,31,16,tzinfo=timezone.utc)
    assert end==datetime(2026,11,1,16,tzinfo=timezone.utc)
    with pytest.raises(HTTPException):date_bounds(date(2026,11,2),date(2026,11,1))


@pytest.mark.parametrize('day', [date(1000, 12, 31), date(9999, 1, 1), date.max])
def test_date_filters_reject_unsupported_years_at_either_bound(day):
    for bounds in ((day, None), (None, day)):
        with pytest.raises(HTTPException, match='1001 through 9998') as error:
            date_bounds(*bounds)
        assert error.value.status_code == 422


def test_date_filters_accept_documented_endpoints():
    assert date_bounds(date(1001, 1, 1), date(9998, 12, 31)) == (
        datetime(1000, 12, 31, 16), datetime(9998, 12, 31, 16)
    )


def test_order_pagination_reaches_older_records_without_cross_customer_leaks(client,database):
    with database.begin() as s:
        s.add_all([Order(request_key=f'page-order-{i}',request_hash='a'*64,branch_id=1,
            customer_id=1 if i<120 else 2,cashier_user_id=1,subtotal=Decimal('5'),discount=0,total=Decimal('5'),
            created_at=datetime(2026,11,1,12)) for i in range(125)])
    staff=auth(client)
    first=client.get('/api/orders?paged=true&limit=25',headers=staff).json()
    last=client.get('/api/orders?paged=true&limit=25&offset=100',headers=staff).json()
    assert first['total']==last['total']==125
    assert len(last['items'])==25 and last['items'][-1]['order_id']==1
    assert not {row['order_id'] for row in first['items']} & {row['order_id'] for row in last['items']}
    buyer=auth(client,'buyer@example.test')
    owned=client.get('/api/orders?paged=true&limit=100&offset=100',headers=buyer).json()
    assert owned['total']==120 and len(owned['items'])==20
    assert all(row['customer_id']==1 for row in owned['items'])
    assert client.get('/api/orders?start_date=2026-11-02&end_date=2026-11-01',headers=staff).status_code==422
    assert client.get('/api/orders?offset=-1',headers=staff).status_code==422
    assert client.get('/api/orders?limit=1000',headers=staff).status_code==422


@pytest.mark.parametrize('text,label',[
    ('Delicious food and wonderful friendly service!','positive'),
    ('The food was awful and service was terrible.','negative'),
    ('I ordered rice at noon.','neutral'),
    ('This food is not good.','negative'),
])
def test_sentiment_uses_text_with_negation(text,label):
    result=analyse_text(text)
    assert result['label']==label
    assert -1<=result['score']<=1 and result['method']=='vader-3.3.2'
    assert len(result['text_hash'])==64
    assert analyse_text('[Sample review] '+text)['label']==label


def test_sentiment_projection_never_exposes_internal_review_ids_or_hash():
    from app.routes import public_review
    doc=dict(rating=1,text='Excellent food!',sentiment_analysis=analyse_text('Excellent food!'),replies=[])
    public=public_review(doc)
    assert public['sentiment']['label']=='positive'  # star rating is not classifier input
    assert set(public['sentiment'])=={'label','score','method'}

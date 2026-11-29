"""Production-image API write smoke in a dedicated, disposable MariaDB database.

Not a benchmark. No operational SQL rows or MongoDB documents are written.
The external wrapper creates/removes the exact UUID database and temporary grant.
"""
import argparse
import asyncio
from datetime import datetime,timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import secrets

import httpx
from sqlalchemy import func,select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.analytics import initialize_views
import app.auth as auth
from app.config import DATABASE_URL
from app.database import Base,get_session,make_engine
from app.main import app
from app.models import Branch,BranchStock,Customer,Ingredient,LoyaltyAdjustment,LoyaltyTransaction,MenuItem,Order,RecipeComponent,User
import app.routes as routes


async def run(name,output):
    assert re.fullmatch(r'hf_smoke_[0-9a-f]{12}',name)
    isolated=make_engine(make_url(DATABASE_URL).set(database=name).render_as_string(hide_password=False))
    Base.metadata.create_all(isolated)
    initialize_views(isolated)
    factory=sessionmaker(bind=isolated,expire_on_commit=False)
    password=secrets.token_urlsafe(24)
    encoded=auth.hash_password(password)
    with factory.begin() as session:
        session.add_all([Branch(id=1,name='Disposable smoke branch',address='Fictional'),
                         Customer(id=1,name='Disposable smoke customer',email='customer@smoke.invalid',points=100),
                         Ingredient(id=1,name='Smoke rice',unit='g'),MenuItem(id=1,name='Smoke meal',price=Decimal('5.00'))])
        session.flush()
        session.add_all([User(id=1,email='staff@smoke.invalid',role='staff',password_hash=encoded),
                         User(id=2,email='customer@smoke.invalid',role='customer',customer_id=1,password_hash=encoded),
                         User(id=3,email='admin@smoke.invalid',role='admin',password_hash=encoded),
                         BranchStock(branch_id=1,ingredient_id=1,quantity=Decimal('10.000')),
                         RecipeComponent(menu_item_id=1,ingredient_id=1,quantity=Decimal('2.000'))])
    original_auth,original_engine=auth.SessionLocal,routes.engine
    auth.SessionLocal,routes.engine=factory,isolated
    def override():
        with factory() as session: yield session
    app.dependency_overrides[get_session]=override
    checks=[]
    def check(label,passed): checks.append({'check':label,'passed':bool(passed)})
    transport=httpx.ASGITransport(app=app)
    clients={role:httpx.AsyncClient(transport=transport,base_url='https://smoke.invalid',headers={'Origin':'https://smoke.invalid'}) for role in ('staff','customer','admin')}
    try:
        for role,client in clients.items():
            response=await client.post('/api/auth/login',headers={'X-HawkerFlow-Browser-Session':'1'},json={'email':role+'@smoke.invalid','password':password})
            check(role+'_fixture_login',response.status_code==200)
        staff,customer,admin=(clients[role] for role in ('staff','customer','admin'))
        check('menu_browse',(await customer.get('/api/menu')).status_code==200)
        cart={'request_key':name+'_order1','branch_id':1,'customer_id':1,'lines':[{'menu_item_id':1,'quantity':1}]}
        check('customer_cannot_create_cash_sale',(await customer.post('/api/orders',json=cart)).status_code==403)
        created=await staff.post('/api/orders',json=cart)
        check('transactional_checkout',created.status_code==201 and created.json().get('total')=='5.00')
        repeat=await staff.post('/api/orders',json=cart)
        check('checkout_idempotency',repeat.status_code==201 and repeat.json()==created.json())
        with factory() as session:
            check('checkout_stock_deduction',session.get(BranchStock,(1,1)).quantity==Decimal('8.000'))
            check('checkout_points_earned',session.get(Customer,1).points==105)
            check('only_one_order_after_retry',session.scalar(select(func.count()).select_from(Order))==1)
        receipt=await customer.get('/api/orders/'+str(created.json()['order_id']))
        check('customer_purchase_receipt',receipt.status_code==200 and receipt.json()['points_earned']==5)
        delivery={'request_key':name+'_receipt','branch_id':1,'ingredient_id':1,'quantity':'2.000','note':'Disposable fixture'}
        added=await staff.post('/api/stock/receipts',json=delivery)
        check('inventory_delivery',added.status_code==201 and Decimal(added.json()['quantity'])==Decimal('10.000'))
        check('delivery_idempotency',(await staff.post('/api/stock/receipts',json=delivery)).json()==added.json())
        redeem=await staff.post('/api/orders',json={**cart,'request_key':name+'_order2','redeem_points':100})
        check('loyalty_redemption',redeem.status_code==201 and redeem.json()['total']=='4.00')
        with factory() as session:
            check('redemption_balance_and_ledger',session.get(Customer,1).points==9 and sorted(session.scalars(select(LoyaltyTransaction.delta)))==[-100,4,5])
        corrected=await admin.put('/api/loyalty/customers/1/points',json={'points':11,'expected_points':9,'reason':'Disposable smoke fixture'})
        check('admin_audited_loyalty_correction',corrected.status_code==200)
        with factory() as session:
            check('loyalty_correction_persisted_in_fixture',session.get(Customer,1).points==11 and session.scalar(select(func.count()).select_from(LoyaltyAdjustment))==1)
        for path in ('/api/stock','/api/stock/movements','/api/analytics/stock-forecast','/api/analytics/sql','/api/loyalty?paged=true'):
            check('fixture_'+path.replace('/','_'),(await staff.get(path)).status_code==200)
        check('customer_stock_permission',(await customer.get('/api/stock')).status_code==403)
        check('staff_accounts_permission',(await staff.get('/api/accounts')).status_code==403)
        check('admin_accounts_permission',(await admin.get('/api/accounts')).status_code==200)
    finally:
        for client in clients.values(): await client.aclose()
        app.dependency_overrides.clear()
        auth.SessionLocal,routes.engine=original_auth,original_engine
        isolated.dispose()
    result={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'passed':all(c['passed'] for c in checks),
            'checks':checks,'scope':'ASGI API processing and real MariaDB transactions in UUID-isolated schema; not public HTTP write transactions or benchmarks',
            'operational_databases_written':False,'mongo_operations_performed':False}
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'passed':result['passed'],'checks':len(checks),'failed':[c['check'] for c in checks if not c['passed']]}))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    raise SystemExit(asyncio.run(run(args.database,args.output)))

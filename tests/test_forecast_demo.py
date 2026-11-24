from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from sqlalchemy import select,func
from sqlalchemy.orm import sessionmaker
from app.database import Base,make_engine
from app.models import BranchStock,Order,StockMovement,Customer,LoyaltyTransaction
from app.services.forecast import stock_forecast
from app.demo_forecast import seed_forecast_demo


def test_recent_demo_has_consistent_stock_points_and_repeatable_sales(tmp_path,monkeypatch):
    import app.cli as cli
    engine=make_engine(f'sqlite:///{tmp_path / "demo.sqlite"}')
    Base.metadata.create_all(engine);factory=sessionmaker(bind=engine,expire_on_commit=False)
    monkeypatch.setattr(cli,'SessionLocal',factory);cli.seed_sql()
    docs={}
    class Collection:
        def update_one(self,query,update,upsert=False):
            if query['order_id'] not in docs:docs[query['order_id']]=update['$setOnInsert']
    db=SimpleNamespace(reviews=Collection())
    with factory() as s:before={(row.branch_id,row.ingredient_id):row.quantity for row in s.scalars(select(BranchStock))}
    try:
        result=seed_forecast_demo(factory,db,today=date(2026,11,25));assert result['sample_orders_added']==140
        assert len(docs)==140
        with factory() as s:
            for key,value in before.items():assert s.get(BranchStock,key).quantity==value
            forecast=stock_forecast(s,today=date(2026,11,25))
            demo=[row for row in forecast['items'] if '(sample)' in row['ingredient']]
            assert len(demo)==15
            assert {row['estimated_days_remaining'] for row in demo}=={'2.0','3.0','4.0','5.0','6.0'}
            for row in demo:
                balance=s.scalar(select(func.sum(StockMovement.delta)).where(StockMovement.branch_id==row['branch_id'],StockMovement.ingredient_id==row['ingredient_id']))
                assert Decimal(row['quantity'])==balance
            for customer in s.scalars(select(Customer)):
                earned=s.scalar(select(func.coalesce(func.sum(LoyaltyTransaction.delta),0)).where(LoyaltyTransaction.customer_id==customer.id))
                assert customer.points==earned
        # Resume the original anchor even when the command is repeated on another date.
        assert seed_forecast_demo(factory,db,today=date(2026,12,1))['sample_orders_added']==0
        with factory() as s:assert s.scalar(select(func.count()).select_from(Order))==340
    finally:engine.dispose()

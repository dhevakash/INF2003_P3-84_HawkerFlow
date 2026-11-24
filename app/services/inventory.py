from decimal import Decimal
import hashlib
import json
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models import BranchStock, StockAdjustment, StockMovement, StockReceipt
from app.services.checkout import BusinessError


def restock(session, payload, actor_id, *, created_at=None):
    content = payload.model_dump(mode='json', exclude={'request_key'})
    content.update(quantity=format(payload.quantity, '.3f'), actor_user_id=actor_id)
    digest = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()

    def retry(receipt):
        if receipt.request_hash != digest:
            raise BusinessError('This delivery request was already used for different details.')
        return {'receipt_id': receipt.id, 'quantity': format(receipt.balance_after, '.3f')}

    try:
        with session.begin():
            previous = session.scalar(select(StockReceipt).where(StockReceipt.request_key == payload.request_key))
            if previous:
                return retry(previous)
            stock = session.scalar(select(BranchStock).where(
                BranchStock.branch_id == payload.branch_id,
                BranchStock.ingredient_id == payload.ingredient_id).with_for_update())
            if stock is None:
                raise BusinessError('Configure the branch/ingredient stock row first.', 422)
            balance = stock.quantity + payload.quantity
            if balance > Decimal('99999999999.999'):
                raise BusinessError('The resulting stock quantity exceeds the supported limit.', 422)
            receipt = StockReceipt(**payload.model_dump(), request_hash=digest,
                                   balance_after=balance, actor_user_id=actor_id)
            if created_at is not None:
                receipt.created_at = created_at
            session.add(receipt)
            session.flush()
            stock.quantity = balance
            session.add(StockMovement(branch_id=payload.branch_id,
                ingredient_id=payload.ingredient_id, delta=payload.quantity, receipt_id=receipt.id, created_at=receipt.created_at))
            return {'receipt_id': receipt.id, 'quantity': format(balance, '.3f')}
    except IntegrityError:
        session.rollback()
        # A concurrent request may have committed the same delivery first.
        with session.begin():
            previous = session.scalar(select(StockReceipt).where(StockReceipt.request_key == payload.request_key))
            if previous:
                return retry(previous)
        raise


def set_reorder_level(session, branch_id, ingredient_id, payload):
    with session.begin():
        stock = session.scalar(select(BranchStock).where(
            BranchStock.branch_id == branch_id,
            BranchStock.ingredient_id == ingredient_id).with_for_update())
        if stock is None:
            raise BusinessError('Stock record not found.', 404)
        if stock.reorder_level != payload.expected_reorder_level:
            raise BusinessError('The reorder level changed. Refresh Stock and try again.')
        stock.reorder_level = payload.reorder_level
        return {'branch_id': branch_id, 'ingredient_id': ingredient_id,
                'reorder_level': format(stock.reorder_level, '.3f')}


def adjust_stock(session, branch_id, ingredient_id, payload, actor_id):
    """Lock and compare the displayed balance before committing an audited correction."""
    with session.begin():
        stock = session.scalar(select(BranchStock).where(
            BranchStock.branch_id == branch_id,
            BranchStock.ingredient_id == ingredient_id).with_for_update())
        if stock is None:
            raise BusinessError('Stock record not found.', 404)
        if stock.quantity != payload.expected_quantity:
            raise BusinessError('Stock has changed since you opened it. Refresh Stock and try again.')
        delta = payload.quantity - stock.quantity
        if not delta:
            raise BusinessError('Enter a different quantity to record a correction.', 422)
        adjustment = StockAdjustment(branch_id=branch_id, ingredient_id=ingredient_id,
            previous_quantity=stock.quantity, quantity=payload.quantity,
            actor_user_id=actor_id, reason=payload.reason)
        session.add(adjustment)
        session.flush()
        stock.quantity = payload.quantity
        session.add(StockMovement(branch_id=branch_id, ingredient_id=ingredient_id,
            delta=delta, adjustment_id=adjustment.id, created_at=adjustment.created_at))
        result = {'adjustment_id': adjustment.id, 'previous_quantity': str(adjustment.previous_quantity),
                  'quantity': str(stock.quantity)}
    return result

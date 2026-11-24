"""Explainable estimates from recorded ingredient consumption, not today's recipes."""
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_CEILING

from sqlalchemy import DateTime, bindparam, text

SINGAPORE = timezone(timedelta(hours=8))

# Receipts and manual corrections are excluded. Divide by ALL completed days,
# including days with no sales; averaging only sale dates exaggerates demand.
USAGE_SQL = '''WITH usage_totals AS (
    SELECT branch_id, ingredient_id, SUM(-delta) AS used,
           COUNT(DISTINCT order_id) AS orders_using_ingredient
    FROM stock_movements
    WHERE order_id IS NOT NULL AND delta < 0
      AND created_at >= :start AND created_at < :end
    GROUP BY branch_id, ingredient_id
)
SELECT s.branch_id, b.name AS branch, s.ingredient_id, i.name AS ingredient,
       i.unit, s.quantity, s.reorder_level, COALESCE(u.used, 0) AS used,
       COALESCE(u.orders_using_ingredient, 0) AS orders_using_ingredient
FROM branch_stock s
JOIN branches b ON b.id = s.branch_id
JOIN ingredients i ON i.id = s.ingredient_id
LEFT JOIN usage_totals u ON u.branch_id=s.branch_id AND u.ingredient_id=s.ingredient_id
WHERE (:branch_id IS NULL OR s.branch_id = :branch_id)
ORDER BY s.branch_id, s.ingredient_id'''


def stock_forecast(session, *, branch_id=None, lookback_days=28, cover_days=7, today=None):
    today = today or datetime.now(SINGAPORE).date()
    end_local = datetime.combine(today, time.min, SINGAPORE)
    start_local = end_local - timedelta(days=lookback_days)
    params = {'start': start_local.astimezone(timezone.utc).replace(tzinfo=None),
              'end': end_local.astimezone(timezone.utc).replace(tzinfo=None), 'branch_id': branch_id}
    estimates = []
    query = text(USAGE_SQL).bindparams(bindparam('start', type_=DateTime), bindparam('end', type_=DateTime))
    for row in session.execute(query, params).mappings():
        quantity, threshold, used = (Decimal(str(row[key])) for key in ('quantity', 'reorder_level', 'used'))
        average = used / Decimal(lookback_days)
        target = max(threshold, average * cover_days)
        suggested = max(Decimal(0), target - quantity).quantize(Decimal('.001'), rounding=ROUND_CEILING)
        days = quantity / average if average else None
        estimates.append({
            'branch_id': row['branch_id'], 'branch': row['branch'],
            'ingredient_id': row['ingredient_id'], 'ingredient': row['ingredient'], 'unit': row['unit'],
            'quantity': format(quantity, '.3f'), 'reorder_level': format(threshold, '.3f'),
            'used': format(used, '.3f'), 'average_daily_usage': format(average, '.6f'),
            'estimated_days_remaining': format(days, '.1f') if days is not None else None,
            'suggested_restock': format(suggested, '.3f'),
            'orders_using_ingredient': row['orders_using_ingredient'],
            'basis': 'Recent sales' if used else 'No recent usage; reorder threshold only',
        })
    return {'as_of': today.isoformat(), 'timezone': 'Asia/Singapore',
            'usage_start': start_local.date().isoformat(),
            'usage_end': (today - timedelta(days=1)).isoformat(),
            'lookback_days': lookback_days, 'cover_days': cover_days,
            'assumptions': 'Average = recorded sale usage / all days in the period, including zero-sale days. '
                'Days remaining = current stock / average. Restock = max(0, max(reorder level, '
                'average × coverage days) − current stock). Current-day sales are excluded from the average. '
                'Estimates assume similar future demand and ignore supplier lead time, spoilage and future deliveries.',
            'items': estimates}

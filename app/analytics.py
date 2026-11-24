"""Visible SQL for assessment: views, joins, aggregates, nested query and window rank."""
from sqlalchemy import text

VIEWS = {
    'v_branch_sales': '''SELECT b.id AS branch_id, b.name AS branch,
        COUNT(o.id) AS orders, COALESCE(SUM(o.total), 0) AS revenue
        FROM branches b LEFT JOIN orders o ON o.branch_id = b.id
        GROUP BY b.id, b.name''',
    'v_item_sales': '''SELECT m.id AS menu_item_id, m.name,
        COALESCE(SUM(l.quantity), 0) AS units,
        COALESCE(SUM(l.quantity * l.unit_price), 0) AS gross_sales
        FROM menu_items m LEFT JOIN order_lines l ON l.menu_item_id = m.id
        GROUP BY m.id, m.name''',
}
RANKED_SALES = '''WITH totals AS (SELECT * FROM v_branch_sales)
    SELECT branch_id, branch, orders, revenue,
           DENSE_RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
    FROM totals ORDER BY revenue_rank, branch_id'''
ABOVE_AVERAGE_CUSTOMERS = '''SELECT c.id, c.name, SUM(o.total) AS spend
    FROM customers c JOIN orders o ON o.customer_id = c.id
    GROUP BY c.id, c.name
    HAVING SUM(o.total) > (SELECT AVG(t.spend) FROM
        (SELECT SUM(total) AS spend FROM orders GROUP BY customer_id) t)
    ORDER BY spend DESC'''


def initialize_views(engine):
    with engine.begin() as connection:
        for name, query in VIEWS.items():
            connection.execute(text(f'DROP VIEW IF EXISTS {name}'))
            connection.execute(text(f'CREATE VIEW {name} AS {query}'))


def rows(session, sql, params=None):
    return [dict(row) for row in session.execute(text(sql), params or {}).mappings()]


def sales_report(session, branch_id=None, start=None, end=None):
    if branch_id is None and start is None and end is None:
        return {'branches': rows(session, RANKED_SALES),
                'items': rows(session, 'SELECT * FROM v_item_sales ORDER BY gross_sales DESC'),
                'above_average_customers': rows(session, ABOVE_AVERAGE_CUSTOMERS)}
    params = {'branch': branch_id, 'start': start, 'end': end}
    condition = '(:branch IS NULL OR o.branch_id=:branch) AND (:start IS NULL OR o.created_at>=:start) AND (:end IS NULL OR o.created_at<:end)'
    totals = f'''WITH totals AS (
        SELECT b.id AS branch_id,b.name AS branch,COUNT(o.id) AS orders,COALESCE(SUM(o.total),0) AS revenue
        FROM branches b LEFT JOIN orders o ON o.branch_id=b.id AND {condition}
        WHERE (:branch IS NULL OR b.id=:branch) GROUP BY b.id,b.name)
        SELECT *,DENSE_RANK() OVER (ORDER BY revenue DESC) AS revenue_rank FROM totals ORDER BY revenue_rank,branch_id'''
    items = f'''SELECT m.id AS menu_item_id,m.name,SUM(l.quantity) AS units,SUM(l.quantity*l.unit_price) AS gross_sales
        FROM order_lines l JOIN orders o ON o.id=l.order_id JOIN menu_items m ON m.id=l.menu_item_id
        WHERE {condition} GROUP BY m.id,m.name ORDER BY gross_sales DESC'''
    customers = f'''WITH spending AS (SELECT c.id,c.name,SUM(o.total) AS spend
        FROM customers c JOIN orders o ON o.customer_id=c.id WHERE {condition} GROUP BY c.id,c.name)
        SELECT * FROM spending WHERE spend>(SELECT AVG(spend) FROM spending) ORDER BY spend DESC'''
    return {'branches': rows(session, totals, params), 'items': rows(session, items, params),
            'above_average_customers': rows(session, customers, params)}

-- Generated from app/analytics.py and app/services/forecast.py; bind parameters, never interpolate values.

CREATE VIEW v_branch_sales AS SELECT b.id AS branch_id, b.name AS branch,
        COUNT(o.id) AS orders, COALESCE(SUM(o.total), 0) AS revenue
        FROM branches b LEFT JOIN orders o ON o.branch_id = b.id
        GROUP BY b.id, b.name;

CREATE VIEW v_item_sales AS SELECT m.id AS menu_item_id, m.name,
        COALESCE(SUM(l.quantity), 0) AS units,
        COALESCE(SUM(l.quantity * l.unit_price), 0) AS gross_sales
        FROM menu_items m LEFT JOIN order_lines l ON l.menu_item_id = m.id
        GROUP BY m.id, m.name;

-- Unfiltered branch ranking
WITH totals AS (SELECT * FROM v_branch_sales)
    SELECT branch_id, branch, orders, revenue,
           DENSE_RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
    FROM totals ORDER BY revenue_rank, branch_id;

-- Unfiltered nested customer spending
SELECT c.id, c.name, SUM(o.total) AS spend
    FROM customers c JOIN orders o ON o.customer_id = c.id
    GROUP BY c.id, c.name
    HAVING SUM(o.total) > (SELECT AVG(t.spend) FROM
        (SELECT SUM(total) AS spend FROM orders GROUP BY customer_id) t)
    ORDER BY spend DESC;

-- Filtered report; :branch, :start, :end are bound parameters
WITH totals AS (
        SELECT b.id AS branch_id,b.name AS branch,COUNT(o.id) AS orders,COALESCE(SUM(o.total),0) AS revenue
        FROM branches b LEFT JOIN orders o ON o.branch_id=b.id AND (:branch IS NULL OR o.branch_id=:branch) AND (:start IS NULL OR o.created_at>=:start) AND (:end IS NULL OR o.created_at<:end)
        WHERE (:branch IS NULL OR b.id=:branch) GROUP BY b.id,b.name)
        SELECT *,DENSE_RANK() OVER (ORDER BY revenue DESC) AS revenue_rank FROM totals ORDER BY revenue_rank,branch_id;

-- Filtered report; :branch, :start, :end are bound parameters
SELECT m.id AS menu_item_id,m.name,SUM(l.quantity) AS units,SUM(l.quantity*l.unit_price) AS gross_sales
        FROM order_lines l JOIN orders o ON o.id=l.order_id JOIN menu_items m ON m.id=l.menu_item_id
        WHERE (:branch IS NULL OR o.branch_id=:branch) AND (:start IS NULL OR o.created_at>=:start) AND (:end IS NULL OR o.created_at<:end) GROUP BY m.id,m.name ORDER BY gross_sales DESC;

-- Filtered report; :branch, :start, :end are bound parameters
WITH spending AS (SELECT c.id,c.name,SUM(o.total) AS spend
        FROM customers c JOIN orders o ON o.customer_id=c.id WHERE (:branch IS NULL OR o.branch_id=:branch) AND (:start IS NULL OR o.created_at>=:start) AND (:end IS NULL OR o.created_at<:end) GROUP BY c.id,c.name)
        SELECT * FROM spending WHERE spend>(SELECT AVG(spend) FROM spending) ORDER BY spend DESC;

-- Ingredient consumption forecast; :start, :end, :branch_id
WITH usage_totals AS (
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
ORDER BY s.branch_id, s.ingredient_id;

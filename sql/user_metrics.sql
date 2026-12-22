-- Одна строка на участника теста. Группу делили по людям, поэтому и считаем по людям.
WITH assigned AS (          -- повторы сворачиваем, попавших в обе группы убираем
    SELECT user_id, min(variant) AS variant, min(assigned_at) AS assigned_at
    FROM assignments
    GROUP BY user_id
    HAVING count(DISTINCT variant) = 1
),
post AS (                   -- 7 дней после входа; заказы сворачиваем ДО соединения, чтобы не размножить людей
    SELECT a.user_id,
           count(*) AS n_orders,
           sum(CASE WHEN o.cancelled THEN 0 ELSE o.amount END) AS revenue,
           arg_min(o.cancelled, o.created_at)::int AS first_cancelled
    FROM assigned a
    JOIN orders o ON o.user_id = a.user_id
                 AND o.created_at >= a.assigned_at
                 AND o.created_at < a.assigned_at + INTERVAL 7 DAY
    GROUP BY a.user_id
),
pre AS (                    -- 28 дней до входа: нужно для CUPED, вариант на это повлиять не мог
    SELECT a.user_id, sum(CASE WHEN o.cancelled THEN 0 ELSE o.amount END) AS pre_revenue
    FROM assigned a
    JOIN orders o ON o.user_id = a.user_id
                 AND o.created_at < a.assigned_at
                 AND o.created_at >= a.assigned_at - INTERVAL 28 DAY
    GROUP BY a.user_id
)
SELECT a.user_id, a.variant, u.platform,
       a.assigned_at::date AS day,
       (post.user_id IS NOT NULL)::int AS converted,
       coalesce(post.first_cancelled, 0) AS first_cancelled,
       coalesce(post.revenue, 0) AS revenue,
       coalesce(pre.pre_revenue, 0) AS pre_revenue
FROM assigned a
JOIN users u ON u.user_id = a.user_id AND NOT u.is_test
LEFT JOIN post ON post.user_id = a.user_id
LEFT JOIN pre ON pre.user_id = a.user_id
ORDER BY a.user_id;

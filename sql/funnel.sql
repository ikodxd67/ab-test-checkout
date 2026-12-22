-- Сколько людей дошло до каждого шага. Считаем людей, а не события: дубли отправки не мешают.
SELECT m.variant,
       count(DISTINCT m.user_id) AS checkout_open,
       count(DISTINCT m.user_id) FILTER (WHERE e.event = 'details_filled') AS details_filled,
       count(DISTINCT m.user_id) FILTER (WHERE e.event = 'payment_started') AS payment_started,
       count(DISTINCT m.user_id) FILTER (WHERE e.event = 'order_paid') AS order_paid
FROM user_metrics m
LEFT JOIN events e ON e.user_id = m.user_id
GROUP BY m.variant
ORDER BY m.variant;

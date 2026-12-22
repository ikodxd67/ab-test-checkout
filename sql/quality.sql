-- Что не так с сырыми данными: по строке на проверку.
SELECT 'повторные записи о назначении' AS "проверка", count(*) - count(DISTINCT (user_id, variant)) AS "найдено" FROM assignments
UNION ALL
SELECT 'люди в обеих группах', count(*) FROM (SELECT user_id FROM assignments GROUP BY user_id HAVING count(DISTINCT variant) > 1)
UNION ALL
SELECT 'тестовые аккаунты', count(*) FROM users WHERE is_test
UNION ALL
SELECT 'дубли событий', count(*) - count(DISTINCT (user_id, ts, event)) FROM events
UNION ALL
SELECT 'назначения без человека в users', count(*) FROM assignments LEFT JOIN users USING (user_id) WHERE users.user_id IS NULL
UNION ALL
SELECT 'дни теста без назначений', 14 - count(DISTINCT assigned_at::date) FROM assignments;

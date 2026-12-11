-- (a) PENDING transfers older than 1 hour, with customer and recipient names
SELECT t.id,
       c.full_name AS customer,
       r.full_name AS recipient,
       t.amount,
       t.fee,
       t.total,
       t.created_at
FROM transfers t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - interval '1 hour'
ORDER BY t.created_at;

-- (b) Total amount and total fees per customer for this month
-- Assumption: CANCELLED and FAILED transfers are not counted because no money was moved
SELECT c.id,
       c.full_name AS customer,
       count(*)    AS transfers,
       sum(t.amount) AS total_amount,
       sum(t.fee)    AS total_fees
FROM transfers t
JOIN customers c ON c.id = t.customer_id
WHERE t.status IN ('PENDING', 'PAID')
  AND t.created_at >= date_trunc('month', now())
  AND t.created_at <  date_trunc('month', now()) + interval '1 month'
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC;

-- (c) Customers who have never sent a transfer
SELECT c.id, c.full_name, c.email
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM transfers t WHERE t.customer_id = c.id)
ORDER BY c.id;

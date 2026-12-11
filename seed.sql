-- Sample data

-- All four demo accounts use the demo password  Wiremit#2026
INSERT INTO customers (id, full_name, email, password_hash) VALUES
    (1, 'Tendai Moyo',   'tendai.moyo@example.com',   'pbkdf2_sha256$600000$767fa5a5560aaaa9e3748d8c1e64b76f$179e16ba8b10c52f8ce4f14d1f7fa1771056b2c06a1364ff75238a7dd029959c'),
    (2, 'Rudo Ncube',    'rudo.ncube@example.com',    'pbkdf2_sha256$600000$6af95049dd0b91b1635871690a8f97fc$c8b8ac97d087d213202e34a52a0d879394fdd78a0e89d54d4f2262407e47224f'),
    (3, 'Farai Dube',    'farai.dube@example.com',    'pbkdf2_sha256$600000$474f57a782d9c0db0f2f05f4d79c5126$ad415db9271ab101627c0258b2bbffb8fae18c67d0b9232a41fe6fbf8b30fd4f'),
    (4, 'Chipo Sibanda', 'chipo.sibanda@example.com', 'pbkdf2_sha256$600000$f75a19b6e67a64ac62f736e082101ff8$b7d54e5d212d5391dc96c2ce9f03cdd10c1acbd611057f03fb050d379f6193e2');   -- never sends a transfer

INSERT INTO recipients (id, customer_id, full_name, country, account_ref) VALUES
    (1, 1, 'Mai Moyo',        'ZW', 'ECO-0011223'),
    (2, 1, 'Tafara Moyo',     'ZW', 'ECO-0044556'),
    (3, 2, 'Blessing Ncube',  'ZW', 'MPS-7788990'),
    (4, 2, 'Nomsa Ncube',     'ZA', 'FNB-1239874'),
    (5, 3, 'Tinashe Dube',    'ZW', 'ECO-0099887');

-- fee = max(2.00, 3% of amount rounded half up to cents); total = amount + fee
INSERT INTO transfers (id, customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    ( 1, 1, 1,  100.00,  3.00,  103.00, 'PAID',      date_trunc('month', now()) + interval '2 hours'),
    ( 2, 1, 2,  250.00,  7.50,  257.50, 'PENDING',   date_trunc('month', now()) + interval '3 hours'),
    ( 3, 1, 1,   40.00,  2.00,   42.00, 'PAID',      date_trunc('month', now()) - interval '5 days'),
    ( 4, 2, 3, 1000.00, 30.00, 1030.00, 'PAID',      date_trunc('month', now()) + interval '4 hours'),
    ( 5, 2, 4,   66.67,  2.00,   68.67, 'FAILED',    date_trunc('month', now()) + interval '5 hours'),
    ( 6, 2, 3,   10.00,  2.00,   12.00, 'CANCELLED', date_trunc('month', now()) + interval '6 hours'),
    ( 7, 3, 5,  500.00, 15.00,  515.00, 'PENDING',   now() - interval '20 minutes'),
    ( 8, 3, 5,   83.50,  2.51,   86.01, 'PAID',      date_trunc('month', now()) + interval '7 hours'),
    ( 9, 1, 2,   20.00,  2.00,   22.00, 'PENDING',   date_trunc('month', now()) - interval '10 days'),
    (10, 2, 4,  300.00,  9.00,  309.00, 'PAID',      date_trunc('month', now()) - interval '20 days'),
    (11, 3, 5,  150.00,  4.50,  154.50, 'PAID',      date_trunc('month', now()) + interval '8 hours'),
    (12, 1, 1,   75.25,  2.26,   77.51, 'PENDING',   date_trunc('month', now()) + interval '9 hours');

-- Keep the id sequences ahead of the explicit ids used above.
SELECT setval(pg_get_serial_sequence('customers',  'id'), (SELECT max(id) FROM customers));
SELECT setval(pg_get_serial_sequence('recipients', 'id'), (SELECT max(id) FROM recipients));
SELECT setval(pg_get_serial_sequence('transfers',  'id'), (SELECT max(id) FROM transfers));

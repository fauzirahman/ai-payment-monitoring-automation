INSERT INTO payments
    (reference, amount, currency, status, customer_id)
VALUES
    ('PAY-001', 150000, 'IDR', 'SUCCESS', 'CUS-001'),
    ('PAY-002', 175000, 'IDR', 'SUCCESS', 'CUS-002'),
    ('PAY-003', 200000, 'IDR', 'SUCCESS', 'CUS-003'),
    ('PAY-004', 15000000, 'IDR', 'SUCCESS', 'CUS-004'),
    ('PAY-005', 125000, 'IDR', 'FAILED', 'CUS-005'),
    ('PAY-006', 225000, 'IDR', 'SUCCESS', 'CUS-006'),
    ('PAY-007', 180000, 'IDR', 'PENDING', 'CUS-007'),
    ('PAY-008', 175000, 'IDR', 'SUCCESS', 'CUS-008'),
    ('PAY-009', 9000000, 'IDR', 'SUCCESS', 'CUS-009'),
    ('PAY-010', 250000, 'IDR', 'SUCCESS', 'CUS-010')
ON CONFLICT (reference) DO NOTHING;

-- Sample data (fictional people, example.com emails). Load right after
-- schema.sql: the tables are brand new, so the identity columns start at 1
-- and the ids in the comments below are exact.
-- Dates are relative to now(), so queries.sql returns the same rows whenever
-- this is loaded.

INSERT INTO customers (full_name, email) VALUES
    ('Tendai Moyo',       'tendai.moyo@example.com'),        -- 1
    ('Rutendo Chikwanha', 'rutendo.chikwanha@example.com'),  -- 2
    ('Farai Ncube',       'farai.ncube@example.com'),        -- 3
    ('Nyasha Dube',       'nyasha.dube@example.com');        -- 4: has a recipient, no transfers

INSERT INTO recipients (customer_id, full_name, phone) VALUES
    (1, 'Grace Moyo',      '+263771000001'),  -- 1
    (1, 'Tapiwa Moyo',     '+263771000002'),  -- 2
    (2, 'Chipo Chikwanha', '+263772000003'),  -- 3
    (3, 'Blessing Ncube',  '+263773000004'),  -- 4
    (4, 'Kudzai Dube',     '+263774000005');  -- 5

-- fee = max(3% of amount rounded half up to the cent, 2.00); total = amount + fee
INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    -- Tendai Moyo
    (1, 1,  100.00,  3.00,  103.00, 'PAID',      greatest(now() - interval '3 hours', date_trunc('month', now()))),                      -- 1
    (1, 2,  500.00, 15.00,  515.00, 'PAID',      greatest(now() - interval '30 minutes', date_trunc('month', now()))),                   -- 2
    (1, 1,  250.00,  7.50,  257.50, 'PENDING',   now() - interval '2 hours'),                      -- 3
    (1, 2,   70.00,  2.10,   72.10, 'PENDING',   now() - interval '10 minutes'),                   -- 4
    (1, 1, 1000.00, 30.00, 1030.00, 'PAID',      date_trunc('month', now()) - interval '2 days'),  -- 5: last month
    -- Rutendo Chikwanha
    (2, 3,   75.50,  2.27,   77.77, 'PENDING',   now() - interval '26 hours'),                     -- 6
    (2, 3,  200.00,  6.00,  206.00, 'PAID',      greatest(now() - interval '1 hour', date_trunc('month', now()))),                       -- 7
    (2, 3,   10.00,  2.00,   12.00, 'FAILED',    now() - interval '5 hours'),                      -- 8
    -- Farai Ncube
    (3, 4,  333.33, 10.00,  343.33, 'PAID',      greatest(now() - interval '2 hours', date_trunc('month', now()))),                      -- 9
    (3, 4,   50.00,  2.00,   52.00, 'PENDING',   now() - interval '3 days'),                       -- 10
    (3, 4,  150.00,  4.50,  154.50, 'CANCELLED', now() - interval '4 hours');                      -- 11

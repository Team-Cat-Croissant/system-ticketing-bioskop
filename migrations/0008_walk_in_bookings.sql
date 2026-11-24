-- A walk-in sale is a normal booking without an associated customer.
ALTER TABLE bookings ALTER COLUMN customer_id DROP NOT NULL;

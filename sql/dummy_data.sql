-- Data fiktif untuk laporan progres, termasuk payment dan laporan pendapatan.
-- Jalankan seluruh file dalam SATU transaksi setelah migration 0001–0006.
SET LOCAL search_path TO system_ticketing_bioskop, pg_temp;
SELECT pg_advisory_xact_lock(72418393);

DO $$
DECLARE
    customer_ids bigint[] := ARRAY[]::bigint[];
    studio_ids bigint[] := ARRAY[]::bigint[];
    movie_ids bigint[] := ARRAY[]::bigint[];
    future_showtime_ids bigint[] := ARRAY[]::bigint[];
    later_showtime_ids bigint[] := ARRAY[]::bigint[];
    full_names text[] := ARRAY[
        'Alya Pratama', 'Bima Saputra', 'Citra Lestari', 'Danu Wijaya',
        'Elma Putri', 'Fajar Santoso', 'Gita Maharani', 'Hadi Kusuma'
    ];
    usernames text[] := ARRAY['alya', 'bima', 'citra', 'danu', 'elma', 'fajar', 'gita', 'hadi'];
    movie_titles text[] := ARRAY[
        '[DUMMY] Petualangan di Langit Senja', '[DUMMY] Misteri Stasiun Tua',
        '[DUMMY] Keluarga di Ujung Pekan', '[DUMMY] Misi Planet Biru'
    ];
    genres text[] := ARRAY['Adventure', 'Mystery', 'Family', 'Sci-Fi'];
    durations integer[] := ARRAY[110, 120, 100, 130];
    ratings text[] := ARRAY['SU', '13+', 'SU', '13+'];
    anchor_date date := (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date;
    customer_key bigint;
    cinema_key bigint;
    studio_key bigint;
    movie_key bigint;
    showtime_key bigint;
    booking_key bigint;
    seat_key bigint;
    starts_time timestamptz;
    price numeric(12,2);
    booking_state text;
    ticket_state text;
    seat_row_var text;
    seat_start integer;
    deadline timestamptz;
    code text;
    payment_code text;
    cinema_name text;
    city_name text;
    address_text text;
    i integer;
    j integer;
    slot integer;
    studio_index integer;
BEGIN
    FOR i IN 1..8 LOOP
        INSERT INTO customers (username, email, phone, is_active)
        VALUES (
            'dummy_' || usernames[i], 'dummy.' || usernames[i] || '@example.com',
            '+628000000' || lpad(i::text, 4, '0'), i <> 8
        ) ON CONFLICT (email) DO NOTHING;

        SELECT customer_id INTO customer_key FROM customers
        WHERE email = 'dummy.' || usernames[i] || '@example.com'
          AND username = 'dummy_' || usernames[i];
        IF customer_key IS NULL THEN
            RAISE EXCEPTION 'Identitas customer dummy bertabrakan: %', usernames[i];
        END IF;
        customer_ids := array_append(customer_ids, customer_key);
        IF i <= 6 THEN
            INSERT INTO profile (customer_id, full_name, description, about)
            VALUES (customer_key, full_names[i], 'Data dummy laporan progres',
                    'Pelanggan fiktif untuk contoh relasi dan reservasi tiket.')
            ON CONFLICT (customer_id) DO NOTHING;
        END IF;
    END LOOP;

    FOR i IN 1..2 LOOP
        cinema_name := CASE i WHEN 1 THEN '[DUMMY] Cinema Merdeka'
                             ELSE '[DUMMY] Cinema Pelangi' END;
        city_name := CASE i WHEN 1 THEN 'Bandung' ELSE 'Jakarta' END;
        address_text := CASE i WHEN 1 THEN 'Jl. Contoh Merdeka No. 10'
                              ELSE 'Jl. Contoh Pelangi No. 20' END;
        SELECT cinema_id INTO cinema_key FROM cinemas
        WHERE name = cinema_name ORDER BY cinema_id LIMIT 1;
        IF cinema_key IS NULL THEN
            INSERT INTO cinemas (name, address, city)
            VALUES (cinema_name, address_text, city_name) RETURNING cinema_id INTO cinema_key;
        END IF;
        FOR j IN 1..2 LOOP
            INSERT INTO studios (cinema_id, studio_name, studio_type)
            VALUES (cinema_key, 'Studio ' || j, CASE j WHEN 1 THEN 'REGULAR' ELSE 'PREMIERE' END)
            ON CONFLICT (cinema_id, studio_name) DO NOTHING;
            SELECT studio_id INTO studio_key FROM studios
            WHERE cinema_id = cinema_key AND studio_name = 'Studio ' || j;
            studio_ids := array_append(studio_ids, studio_key);
            INSERT INTO seats (studio_id, seat_row, seat_number, seat_class, is_active)
            SELECT studio_key, r, n,
                   CASE j WHEN 1 THEN 'REGULAR' ELSE 'VIP' END,
                   NOT (r = 'C' AND n = 8)
            FROM unnest(ARRAY['A', 'B', 'C']) AS rows(r)
            CROSS JOIN generate_series(1, 8) AS numbers(n)
            ON CONFLICT (studio_id, seat_row, seat_number) DO NOTHING;
        END LOOP;
    END LOOP;

    FOR i IN 1..4 LOOP
        SELECT movie_id INTO movie_key FROM movies
        WHERE title = movie_titles[i] ORDER BY movie_id LIMIT 1;
        IF movie_key IS NULL THEN
            INSERT INTO movies (title, synopsis, duration_minutes, age_rating, genre)
            VALUES (movie_titles[i], 'Film fiktif untuk dataset laporan progres.',
                    durations[i], ratings[i], genres[i]) RETURNING movie_id INTO movie_key;
        END IF;
        movie_ids := array_append(movie_ids, movie_key);
    END LOOP;

    FOR i IN 1..4 LOOP
        studio_key := studio_ids[i];
        FOR slot IN 1..3 LOOP
            -- Tiap slot memakai film berbeda; pasangan studio/film mengenali seed lama.
            movie_key := movie_ids[((i + slot - 2) % 4) + 1];
            SELECT showtime_id INTO showtime_key FROM showtimes
            WHERE studio_id = studio_key AND movie_id = movie_key
            ORDER BY showtime_id LIMIT 1;
            IF showtime_key IS NULL THEN
                starts_time := (
                    (anchor_date + CASE slot WHEN 3 THEN -1 ELSE 1 END)::timestamp
                    + make_interval(hours => CASE slot WHEN 2 THEN 18 ELSE 14 END)
                ) AT TIME ZONE 'Asia/Jakarta';
                price := CASE WHEN i % 2 = 1 THEN 45000 ELSE 70000 END;
                INSERT INTO showtimes (
                    movie_id, studio_id, starts_at, ends_at, base_price, status
                ) VALUES (
                    movie_key, studio_key, starts_time,
                    starts_time + make_interval(mins => durations[((i + slot - 2) % 4) + 1]),
                    price, CASE slot WHEN 3 THEN 'COMPLETED' ELSE 'SCHEDULED' END
                ) RETURNING showtime_id INTO showtime_key;
            END IF;
            IF slot = 1 THEN
                future_showtime_ids := array_append(future_showtime_ids, showtime_key);
            ELSIF slot = 2 THEN
                later_showtime_ids := array_append(later_showtime_ids, showtime_key);
            END IF;
        END LOOP;
    END LOOP;

    FOR i IN 1..12 LOOP
        code := 'DUMMY-BK-' || lpad(i::text, 3, '0');
        -- Jangan mengembalikan status/expiry atau mengubah tiket pada pemanggilan ulang.
        IF EXISTS (SELECT 1 FROM bookings WHERE booking_code = code) THEN
            CONTINUE;
        END IF;
        studio_index := ((i - 1) % 4) + 1;
        studio_key := studio_ids[studio_index];
        IF i <= 4 THEN
            showtime_key := future_showtime_ids[studio_index];
            booking_state := 'PENDING';
            ticket_state := 'RESERVED';
            seat_row_var := 'A';
            seat_start := 1;
            deadline := CURRENT_TIMESTAMP + interval '45 minutes';
        ELSIF i <= 8 THEN
            showtime_key := later_showtime_ids[studio_index];
            booking_state := CASE WHEN i <= 6 THEN 'CANCELLED' ELSE 'EXPIRED' END;
            ticket_state := booking_state;
            seat_row_var := 'B';
            seat_start := 1;
            deadline := CURRENT_TIMESTAMP - interval '1 hour';
        ELSE
            showtime_key := future_showtime_ids[studio_index];
            booking_state := 'PAID';
            ticket_state := 'ISSUED';
            seat_row_var := 'A';
            seat_start := 3;
            deadline := CURRENT_TIMESTAMP - interval '30 minutes';
        END IF;
        SELECT base_price INTO price FROM showtimes WHERE showtime_id = showtime_key;
        INSERT INTO bookings (booking_code, customer_id, status, total_amount, expires_at, created_at)
        VALUES (code, customer_ids[((i - 1) % 6) + 1], booking_state, price * 2, deadline,
                CASE WHEN i <= 4 THEN CURRENT_TIMESTAMP ELSE CURRENT_TIMESTAMP - interval '2 hours' END)
        RETURNING booking_id INTO booking_key;
        FOR j IN seat_start..seat_start + 1 LOOP
            SELECT seat_id INTO seat_key FROM seats
            WHERE studio_id = studio_key AND seat_row = seat_row_var AND seat_number = j;
            INSERT INTO tickets (
                booking_id, showtime_id, seat_id, ticket_price, status, created_at, issued_at
            )
            SELECT booking_key, showtime_key, seat_key, price, ticket_state, created_at,
                   CASE WHEN ticket_state = 'ISSUED'
                        THEN CURRENT_TIMESTAMP - interval '1 hour 55 minutes' END
            FROM bookings WHERE booking_id = booking_key;
        END LOOP;
    END LOOP;

    -- Payment untuk booking PAID agar laporan pendapatan dan rasio terisi. Pencarian
    -- dilakukan terpisah supaya database yang sudah pernah di-seed tetap mendapat data ini.
    FOR i IN 9..12 LOOP
        code := 'DUMMY-BK-' || lpad(i::text, 3, '0');
        payment_code := 'DUMMY-PAY-' || lpad((i - 8)::text, 3, '0');
        SELECT booking_id, total_amount INTO booking_key, price
        FROM bookings WHERE booking_code = code AND status = 'PAID';
        IF booking_key IS NULL THEN
            CONTINUE;  -- Status diubah pengguna; jangan menimpa keputusan itu.
        END IF;
        INSERT INTO payments (
            booking_id, provider_reference, payment_method, amount, status, paid_at, created_at
        ) VALUES (
            booking_key, payment_code,
            CASE WHEN i % 2 = 0 THEN 'EWALLET' ELSE 'CARD' END,
            price, 'SUCCESS',
            CURRENT_TIMESTAMP - interval '1 hour 50 minutes',
            CURRENT_TIMESTAMP - interval '1 hour 55 minutes'
        ) ON CONFLICT DO NOTHING;
    END LOOP;

    -- Satu percobaan gagal pada booking PENDING agar rasio sukses tidak selalu 100%.
    SELECT booking_id, total_amount INTO booking_key, price
    FROM bookings WHERE booking_code = 'DUMMY-BK-001' AND status = 'PENDING';
    IF booking_key IS NOT NULL THEN
        INSERT INTO payments (
            booking_id, provider_reference, payment_method, amount, status, created_at
        ) VALUES (
            booking_key, 'DUMMY-PAY-FAIL-001', 'CARD', price, 'FAILED', CURRENT_TIMESTAMP
        ) ON CONFLICT DO NOTHING;
    END IF;
END;
$$;

-- Skema awal, setara dengan revisi Alembic 0001 sebelumnya.
CREATE TABLE cinemas (
    id SERIAL NOT NULL,
    name VARCHAR(120) NOT NULL,
    address TEXT NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_cinemas PRIMARY KEY (id)
);

CREATE TABLE customers (
    id SERIAL NOT NULL,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(254) NOT NULL,
    phone VARCHAR(16),
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (id),
    CONSTRAINT uq_customers_email UNIQUE (email)
);

CREATE TABLE movies (
    id SERIAL NOT NULL,
    title VARCHAR(200) NOT NULL,
    synopsis TEXT,
    duration_minutes INTEGER NOT NULL,
    age_rating VARCHAR(10) DEFAULT 'SU' NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_movies PRIMARY KEY (id),
    CONSTRAINT ck_movies_positive_duration CHECK (duration_minutes > 0)
);

CREATE TABLE bookings (
    id SERIAL NOT NULL,
    code VARCHAR(32) NOT NULL,
    customer_id INTEGER NOT NULL,
    status VARCHAR(9) DEFAULT 'pending' NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_bookings PRIMARY KEY (id),
    CONSTRAINT ck_bookings_nonnegative_total CHECK (total_amount >= 0),
    CONSTRAINT fk_bookings_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id),
    CONSTRAINT uq_bookings_code UNIQUE (code),
    CONSTRAINT ck_bookings_booking_status CHECK (status IN ('pending', 'paid', 'cancelled', 'expired'))
);

CREATE INDEX ix_bookings_customer_id ON bookings (customer_id);

CREATE INDEX ix_bookings_expires_at ON bookings (expires_at);

CREATE TABLE profile (
    id SERIAL NOT NULL,
    customer_id INTEGER NOT NULL,
    address TEXT,
    birth_date DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_profile PRIMARY KEY (id),
    CONSTRAINT fk_profile_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id),
    CONSTRAINT uq_profile_customer_id UNIQUE (customer_id)
);

CREATE TABLE studios (
    id SERIAL NOT NULL,
    cinema_id INTEGER NOT NULL,
    name VARCHAR(80) NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_studios PRIMARY KEY (id),
    CONSTRAINT fk_studios_cinema_id_cinemas FOREIGN KEY(cinema_id) REFERENCES cinemas (id),
    CONSTRAINT uq_studios_cinema_id UNIQUE (cinema_id, name)
);

CREATE INDEX ix_studios_cinema_id ON studios (cinema_id);

CREATE TABLE payments (
    id SERIAL NOT NULL,
    booking_id INTEGER NOT NULL,
    reference VARCHAR(64) NOT NULL,
    method VARCHAR(30) NOT NULL,
    amount NUMERIC(14, 2) NOT NULL,
    status VARCHAR(7) DEFAULT 'pending' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_payments PRIMARY KEY (id),
    CONSTRAINT ck_payments_positive_amount CHECK (amount > 0),
    CONSTRAINT fk_payments_booking_id_bookings FOREIGN KEY(booking_id) REFERENCES bookings (id),
    CONSTRAINT uq_payments_reference UNIQUE (reference),
    CONSTRAINT ck_payments_payment_status CHECK (status IN ('pending', 'success', 'failed'))
);

CREATE INDEX ix_payments_booking_id ON payments (booking_id);

CREATE TABLE seats (
    id SERIAL NOT NULL,
    studio_id INTEGER NOT NULL,
    seat_row VARCHAR(5) NOT NULL,
    seat_number INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_seats PRIMARY KEY (id),
    CONSTRAINT ck_seats_positive_seat_number CHECK (seat_number > 0),
    CONSTRAINT fk_seats_studio_id_studios FOREIGN KEY(studio_id) REFERENCES studios (id),
    CONSTRAINT uq_seats_studio_id UNIQUE (studio_id, seat_row, seat_number)
);

CREATE INDEX ix_seats_studio_id ON seats (studio_id);

CREATE TABLE showtimes (
    id SERIAL NOT NULL,
    movie_id INTEGER NOT NULL,
    studio_id INTEGER NOT NULL,
    starts_at TIMESTAMP WITH TIME ZONE NOT NULL,
    ends_at TIMESTAMP WITH TIME ZONE NOT NULL,
    base_price NUMERIC(14, 2) NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_showtimes PRIMARY KEY (id),
    CONSTRAINT ck_showtimes_nonnegative_base_price CHECK (base_price >= 0),
    CONSTRAINT ck_showtimes_valid_time_range CHECK (ends_at > starts_at),
    CONSTRAINT fk_showtimes_movie_id_movies FOREIGN KEY(movie_id) REFERENCES movies (id),
    CONSTRAINT fk_showtimes_studio_id_studios FOREIGN KEY(studio_id) REFERENCES studios (id),
    CONSTRAINT uq_showtimes_studio_id UNIQUE (studio_id, starts_at)
);

CREATE INDEX ix_showtimes_movie_id ON showtimes (movie_id);

CREATE INDEX ix_showtimes_studio_id ON showtimes (studio_id);

CREATE TABLE tickets (
    id SERIAL NOT NULL,
    booking_id INTEGER NOT NULL,
    showtime_id INTEGER NOT NULL,
    seat_id INTEGER NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    status VARCHAR(9) DEFAULT 'reserved' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_tickets PRIMARY KEY (id),
    CONSTRAINT ck_tickets_nonnegative_price CHECK (price >= 0),
    CONSTRAINT fk_tickets_booking_id_bookings FOREIGN KEY(booking_id) REFERENCES bookings (id),
    CONSTRAINT fk_tickets_seat_id_seats FOREIGN KEY(seat_id) REFERENCES seats (id),
    CONSTRAINT fk_tickets_showtime_id_showtimes FOREIGN KEY(showtime_id) REFERENCES showtimes (id),
    CONSTRAINT ck_tickets_ticket_status CHECK (status IN ('reserved', 'paid', 'cancelled', 'expired'))
);

CREATE INDEX ix_tickets_booking_id ON tickets (booking_id);

CREATE INDEX ix_tickets_seat_id ON tickets (seat_id);

CREATE INDEX ix_tickets_showtime_id ON tickets (showtime_id);

CREATE UNIQUE INDEX uq_tickets_active_showtime_seat ON tickets (showtime_id, seat_id) WHERE status IN ('reserved', 'paid');

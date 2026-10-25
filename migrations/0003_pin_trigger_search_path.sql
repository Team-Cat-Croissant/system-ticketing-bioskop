-- Simpan search_path migrasi agar trigger tetap membaca schema proyek ketika
-- INSERT/UPDATE dipanggil dari psql atau database client dengan search_path berbeda.
ALTER FUNCTION validate_ticket_studio() SET search_path FROM CURRENT;
ALTER FUNCTION prevent_referenced_studio_change() SET search_path FROM CURRENT;

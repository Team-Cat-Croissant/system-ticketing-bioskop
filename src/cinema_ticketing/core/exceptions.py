"""Exception domain untuk service dan pemanggil aplikasi."""


class CinemaError(Exception):
    """Base exception aplikasi."""


class ConfigurationError(CinemaError):
    """Konfigurasi aplikasi tidak valid."""


class ValidationError(CinemaError):
    """Input tidak memenuhi aturan domain."""


class NotFoundError(CinemaError):
    """Entitas tidak ditemukan."""


class ConflictError(CinemaError):
    """Operasi melanggar constraint atau status entitas."""


class AuthenticationError(CinemaError):
    """Identitas staf atau sesi tidak valid."""


class AuthorizationError(CinemaError):
    """Peran staf tidak memiliki izin untuk operasi ini."""

from enum import StrEnum


class StaffRole(StrEnum):
    CASHIER = "cashier"
    OPERATIONS_ADMIN = "operations_admin"
    MANAGER = "manager"

    @property
    def label(self) -> str:
        return {
            StaffRole.CASHIER: "Petugas / Kasir",
            StaffRole.OPERATIONS_ADMIN: "Admin Operasional",
            StaffRole.MANAGER: "Manajer",
        }[self]


class Permission(StrEnum):
    CUSTOMER_READ = "customer.read"
    CUSTOMER_WRITE = "customer.write"
    CUSTOMER_ADMIN = "customer.admin"
    CATALOG_READ = "catalog.read"
    CATALOG_WRITE = "catalog.write"
    BOOKING_READ = "booking.read"
    BOOKING_WRITE = "booking.write"
    BOOKING_EXPIRE = "booking.expire"
    PAYMENT = "payment"
    REPORT_READ = "report.read"


_ROLE_PERMISSIONS = {
    StaffRole.CASHIER: frozenset(
        {
            Permission.CUSTOMER_READ,
            Permission.CUSTOMER_WRITE,
            Permission.CATALOG_READ,
            Permission.BOOKING_READ,
            Permission.BOOKING_WRITE,
            Permission.PAYMENT,
        }
    ),
    StaffRole.OPERATIONS_ADMIN: frozenset(
        {
            Permission.CUSTOMER_READ,
            Permission.CUSTOMER_ADMIN,
            Permission.CATALOG_READ,
            Permission.CATALOG_WRITE,
            Permission.BOOKING_READ,
            Permission.BOOKING_EXPIRE,
        }
    ),
    StaffRole.MANAGER: frozenset({Permission.REPORT_READ}),
}


def allows(role: StaffRole, permission: Permission) -> bool:
    return permission in _ROLE_PERMISSIONS.get(role, ())

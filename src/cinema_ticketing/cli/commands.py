"""Handler CLI meneruskan input ke service; aturan bisnis tetap milik service."""

from argparse import Namespace
from collections.abc import Callable
from typing import TypeAlias

from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.customers.models import Customer, CustomerDetail, Profile, ProfileData
from cinema_ticketing.modules.customers.service import CustomerService, ProfileService

CommandResult: TypeAlias = Customer | CustomerDetail | Profile | list[Customer] | None
CommandHandler: TypeAlias = Callable[[Namespace, Database], CommandResult]


def _profile_data(args: Namespace) -> ProfileData:
    return ProfileData(full_name=args.full_name, description=args.description, about=args.about)


def create_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).create(args.username, args.email, args.phone)


def list_customers(args: Namespace, database: Database) -> list[Customer]:
    return CustomerService(database).list(limit=args.limit, offset=args.offset)


def get_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).get(args.customer_id)


def get_customer_detail(args: Namespace, database: Database) -> CustomerDetail:
    return CustomerService(database).get_detail(args.customer_id)


def find_customer_by_email(args: Namespace, database: Database) -> Customer | None:
    return CustomerService(database).find_by_email(args.email)


def search_customers(args: Namespace, database: Database) -> list[Customer]:
    active = None if args.active == "all" else args.active == "true"
    return CustomerService(database).search(
        args.query, limit=args.limit, offset=args.offset, active=active
    )


def update_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).update(args.customer_id, args.username, args.email, args.phone)


def delete_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).delete(args.customer_id)


def activate_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).activate(args.customer_id)


def deactivate_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).deactivate(args.customer_id)


def set_customer_active(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).set_active(args.customer_id, args.active == "true")


def create_customer_with_profile(args: Namespace, database: Database) -> CustomerDetail:
    return CustomerService(database).create_with_profile(
        args.username, args.email, args.phone, profile=_profile_data(args)
    )


def update_customer_with_profile(args: Namespace, database: Database) -> CustomerDetail:
    return CustomerService(database).update_with_profile(
        args.customer_id, args.username, args.email, args.phone, profile=_profile_data(args)
    )


def create_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).create(args.customer_id, _profile_data(args))


def get_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).get_for_customer(args.customer_id)


def update_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).update(args.customer_id, _profile_data(args))


def delete_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).delete(args.customer_id)

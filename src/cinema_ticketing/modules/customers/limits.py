"""Ukuran field customer/profile sesuai ERD dan migration yang berlaku."""

from cinema_ticketing.shared.limits import EMAIL_MAX_LENGTH

USERNAME_MAX_LENGTH = 120
PROFILE_FULL_NAME_MAX_LENGTH = 120
PROFILE_DESCRIPTION_MAX_LENGTH = 120
PROFILE_ABOUT_MAX_LENGTH = 200
CUSTOMER_SEARCH_MAX_LENGTH = EMAIL_MAX_LENGTH

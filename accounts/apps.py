"""App configuration for the accounts module."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Configuration for Module 1: Authentication and User Management."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
    verbose_name = 'Authentication & User Management'

"""
Custom DRF authentication backend for ApplyEase API and Chrome Extension clients.

Extends DRF's TokenAuthentication with:
- Configurable token expiry controlled by API_TOKEN_EXPIRY_HOURS in settings/.env
- Enforcement of active and email-verified account status on every request
"""

from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import AuthenticationFailed


def get_token_expiry_datetime(token: Token) -> datetime:
    """Calculate the expiration timestamp for a DRF Token using API_TOKEN_EXPIRY_HOURS."""
    expiry_hours = getattr(settings, 'API_TOKEN_EXPIRY_HOURS', 24)
    return token.created + timedelta(hours=expiry_hours)


class ExpiringTokenAuthentication(TokenAuthentication):
    """DRF TokenAuthentication that enforces configurable token expiry and user verification."""

    def authenticate_credentials(self, key: str):
        user, token = super().authenticate_credentials(key)

        if not user.is_active:
            raise AuthenticationFailed('User account is inactive.')

        if not user.email_verified:
            raise AuthenticationFailed('Email address is not verified.')

        if timezone.now() > get_token_expiry_datetime(token):
            token.delete()
            raise AuthenticationFailed('Authentication token has expired. Please log in again.')

        return user, token

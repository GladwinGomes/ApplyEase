"""
Token generation and email verification helpers for the accounts module.

Uses Django's TimestampSigner for tamper-proof, time-limited email verification
tokens whose expiry is controlled by EMAIL_VERIFICATION_EXPIRY_HOURS.
"""

from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db import transaction
from django.urls import reverse

from .models import User

EMAIL_VERIFICATION_SALT = 'applyease-email-verification'


def get_verification_max_age_seconds() -> int:
    """Return the configured email verification token lifetime in seconds."""
    hours = getattr(settings, 'EMAIL_VERIFICATION_EXPIRY_HOURS', 24)
    return int(timedelta(hours=hours).total_seconds())


def generate_email_verification_token(user: User) -> str:
    """Create a signed, timestamped token bound to the user's ID and email."""
    signer = TimestampSigner(salt=EMAIL_VERIFICATION_SALT)
    return signer.sign_object({'uid': user.user_id, 'email': user.email})


def inspect_email_verification_token(token: str) -> tuple[User | None, str]:
    """
    Validate an email verification token WITHOUT modifying database state.

    Used by GET requests to safely display a confirmation page. Returns (user, status)
    where status is one of: 'pending', 'already_verified', 'expired', or 'invalid'.
    """
    signer = TimestampSigner(salt=EMAIL_VERIFICATION_SALT)
    try:
        payload = signer.unsign_object(token, max_age=get_verification_max_age_seconds())
    except SignatureExpired:
        return None, 'expired'
    except BadSignature:
        return None, 'invalid'

    user_id = payload.get('uid')
    email = payload.get('email')
    user = User.objects.filter(user_id=user_id, email=email, is_active=True).first()
    if user is None:
        return None, 'invalid'

    if user.email_verified:
        return user, 'already_verified'

    return user, 'pending'


def confirm_email_verification_token(token: str) -> tuple[User | None, str]:
    """
    Confirm an email verification token on an explicit POST request and mark verified.

    Returns (user, status) where status is one of:
    'verified', 'already_verified', 'expired', or 'invalid'.
    """
    user, token_status = inspect_email_verification_token(token)
    if token_status != 'pending' or user is None:
        return user, token_status

    user.email_verified = True
    user.save(update_fields=['email_verified'])
    return user, 'verified'


def send_verification_email(user: User, request=None) -> str:
    """Send an email containing the verification link and return the URL."""
    token = generate_email_verification_token(user)
    relative_url = reverse('accounts:verify-email', kwargs={'token': token})
    if request is not None:
        verification_url = request.build_absolute_uri(relative_url)
    else:
        verification_url = relative_url

    expiry_hours = getattr(settings, 'EMAIL_VERIFICATION_EXPIRY_HOURS', 24)
    subject = 'Verify your ApplyEase email address'
    message = (
        f'Hi {user.full_name},\n\n'
        f'Welcome to ApplyEase! Please verify your email address by opening the link below '
        f'and confirming your verification:\n'
        f'{verification_url}\n\n'
        f'This verification link will expire in {expiry_hours} hour(s).\n'
        f'If you did not create an ApplyEase account, you can safely ignore this email.'
    )

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
    return verification_url


def register_new_user(*, full_name: str, email: str, password: str, request=None) -> User:
    """Create an unverified Applicant account with a hashed password and send verification email."""
    with transaction.atomic():
        user = User.objects.create_user(
            email=email,
            full_name=full_name,
            password=password,
            role=User.ROLE_APPLICANT,
            email_verified=False,
        )
        send_verification_email(user, request=request)
    return user

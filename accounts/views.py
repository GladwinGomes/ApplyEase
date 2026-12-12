"""
Web and REST API views for ApplyEase Module 1 (Authentication & User Management).

Implements:
- User registration (Web + REST API, rate-limited)
- Two-step email verification: GET shows confirmation page; POST verifies (Web + REST API, rate-limited)
- Web session login & logout + authenticated landing view
- Configurable expiring DRF token login, logout & user info API (Chrome extension compatible)
"""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import update_last_login
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import get_token_expiry_datetime
from .forms import LoginForm, SignupForm
from .models import User
from .serializers import (
    LoginSerializer,
    SignupSerializer,
    UserSummarySerializer,
    VerifyEmailSerializer,
)
from .tokens import (
    confirm_email_verification_token,
    inspect_email_verification_token,
    register_new_user,
)


def _signup_rate(_group, _request) -> str:
    return getattr(settings, 'SIGNUP_RATE_LIMIT', '5/m')


def _verify_email_rate(_group, _request) -> str:
    return getattr(settings, 'VERIFY_EMAIL_RATE_LIMIT', '10/m')


def _login_rate(_group, _request) -> str:
    return getattr(settings, 'LOGIN_RATE_LIMIT', '10/m')


def _verification_message_for_status(verification_status: str) -> tuple[bool, str]:
    """Map verification token status to an (is_success, message) tuple."""
    messages_map = {
        'verified': (True, 'Your email has been verified successfully. You can now log in.'),
        'already_verified': (True, 'Your email address is already verified.'),
        'expired': (False, 'This verification link has expired. Please register again or contact support.'),
        'invalid': (False, 'This verification link is invalid or has been altered.'),
    }
    return messages_map[verification_status]


def _authenticate_active_verified_user(
    email: str,
    password: str,
) -> tuple[User | None, str | None, int]:
    """
    Validate email/password and enforce active and email-verified constraints.

    Checks password before revealing account status to avoid user enumeration.
    Returns (user, error_message, http_status).
    """
    user = User.objects.filter(email__iexact=email).first()
    if user is None or not user.check_password(password):
        return None, 'Invalid email or password.', status.HTTP_401_UNAUTHORIZED

    if not user.is_active:
        return (
            None,
            'This account has been deactivated. Please contact an administrator.',
            status.HTTP_403_FORBIDDEN,
        )

    if not user.email_verified:
        return (
            None,
            'Please verify your email address before logging in.',
            status.HTTP_403_FORBIDDEN,
        )

    return user, None, status.HTTP_200_OK


# ---------------------------------------------------------------------------
# Web Views (Django Templates + Bootstrap 5)
# ---------------------------------------------------------------------------

@ratelimit(key='ip', rate=_signup_rate, method='POST', block=False)
def signup_view(request):
    """Render and process the Bootstrap 5 user registration form."""
    if request.method == 'POST':
        if getattr(request, 'limited', False):
            messages.error(request, 'Too many registration attempts. Please try again shortly.')
            return render(
                request,
                'accounts/signup.html',
                {'form': SignupForm(request.POST)},
                status=429,
            )

        form = SignupForm(request.POST)
        if form.is_valid():
            user = register_new_user(
                full_name=form.cleaned_data['full_name'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
                request=request,
            )
            messages.success(
                request,
                f'Account created for {user.email}. Please check your email to verify your account.',
            )
            return render(
                request,
                'accounts/signup.html',
                {'form': SignupForm(), 'registered_email': user.email},
                status=201,
            )
        return render(request, 'accounts/signup.html', {'form': form}, status=400)

    return render(request, 'accounts/signup.html', {'form': SignupForm()})


@ratelimit(key='ip', rate=_verify_email_rate, method=['GET', 'POST'], block=False)
def verify_email_view(request, token: str):
    """
    Two-step email verification web view.

    - GET: Inspects the token without altering verification status and renders a confirmation page.
    - POST: Confirms verification explicitly after CSRF-protected user submission.
    """
    if getattr(request, 'limited', False):
        return render(
            request,
            'accounts/verify_email_result.html',
            {
                'is_success': False,
                'status_code': 'rate_limited',
                'detail': 'Too many verification attempts. Please try again shortly.',
                'verified_user': None,
            },
            status=429,
        )

    if request.method == 'POST':
        user, verification_status = confirm_email_verification_token(token)
        is_success, detail = _verification_message_for_status(verification_status)
        return render(
            request,
            'accounts/verify_email_result.html',
            {
                'is_success': is_success,
                'status_code': verification_status,
                'detail': detail,
                'verified_user': user,
            },
            status=200 if is_success else 400,
        )

    # GET request: never mutate verification state
    user, token_status = inspect_email_verification_token(token)
    if token_status == 'pending':
        return render(
            request,
            'accounts/verify_email_confirm.html',
            {
                'token': token,
                'pending_user': user,
            },
            status=200,
        )

    is_success, detail = _verification_message_for_status(token_status)
    return render(
        request,
        'accounts/verify_email_result.html',
        {
            'is_success': is_success,
            'status_code': token_status,
            'detail': detail,
            'verified_user': user,
        },
        status=200 if is_success else 400,
    )


@ratelimit(key='ip', rate=_login_rate, method='POST', block=False)
def login_view(request):
    """Render and process the Bootstrap 5 session login form."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    next_url = request.POST.get('next') or request.GET.get('next', '')

    if request.method == 'POST':
        if getattr(request, 'limited', False):
            messages.error(request, 'Too many login attempts. Please try again shortly.')
            return render(
                request,
                'accounts/login.html',
                {'form': LoginForm(request.POST), 'next': next_url},
                status=429,
            )

        form = LoginForm(request.POST)
        if form.is_valid():
            user, error_message, error_status = _authenticate_active_verified_user(
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
            )
            if user is not None:
                auth_login(request, user)
                messages.success(request, f'Welcome back, {user.full_name}!')
                if next_url and url_has_allowed_host_and_scheme(
                    next_url,
                    allowed_hosts={request.get_host()},
                    require_https=request.is_secure(),
                ):
                    return redirect(next_url)
                return redirect('accounts:dashboard')

            form.add_error(None, error_message)
            return render(
                request,
                'accounts/login.html',
                {'form': form, 'next': next_url},
                status=error_status,
            )

        return render(
            request,
            'accounts/login.html',
            {'form': form, 'next': next_url},
            status=400,
        )

    return render(request, 'accounts/login.html', {'form': LoginForm(), 'next': next_url})


@login_required
@require_POST
def logout_view(request):
    """Terminate the user's authenticated web session via CSRF-protected POST."""
    auth_logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('accounts:login')


@login_required
def dashboard_view(request):
    """Minimal authenticated landing view confirming session and role state."""
    return render(request, 'accounts/dashboard.html')


# ---------------------------------------------------------------------------
# REST API Views (DRF — Compatible with Web Clients, Postman & Extension)
# ---------------------------------------------------------------------------

@method_decorator(ratelimit(key='ip', rate=_signup_rate, method='POST', block=False), name='post')
class SignupAPIView(APIView):
    """Register a new Applicant account and dispatch a verification email."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        if getattr(request, 'limited', False):
            return Response(
                {'detail': 'Too many registration attempts. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = register_new_user(
            full_name=serializer.validated_data['full_name'],
            email=serializer.validated_data['email'],
            password=serializer.validated_data['password'],
            request=request,
        )
        return Response(
            {
                'message': 'Registration successful. Please check your email to verify your account.',
                'user': UserSummarySerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(ratelimit(key='ip', rate=_verify_email_rate, method='POST', block=False), name='post')
class VerifyEmailAPIView(APIView):
    """Verify a user's email address via explicit POST with token in request body."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        if getattr(request, 'limited', False):
            return Response(
                {'detail': 'Too many verification attempts. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, verification_status = confirm_email_verification_token(
            serializer.validated_data['token']
        )
        is_success, detail = _verification_message_for_status(verification_status)
        http_status = status.HTTP_200_OK if is_success else status.HTTP_400_BAD_REQUEST

        payload = {
            'verified': is_success,
            'status': verification_status,
            'detail': detail,
        }
        if user is not None:
            payload['user'] = UserSummarySerializer(user).data

        return Response(payload, status=http_status)


@method_decorator(ratelimit(key='ip', rate=_login_rate, method='POST', block=False), name='post')
class LoginAPIView(APIView):
    """Authenticate an active, verified user and issue an expiring DRF token."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        if getattr(request, 'limited', False):
            return Response(
                {'detail': 'Too many login attempts. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, error_message, error_status = _authenticate_active_verified_user(
            email=serializer.validated_data['email'],
            password=serializer.validated_data['password'],
        )
        if user is None:
            return Response({'detail': error_message}, status=error_status)

        # Rotate any previous token so each login yields a fresh expiration window
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        update_last_login(None, user)

        return Response(
            {
                'message': 'Login successful.',
                'token': token.key,
                'expires_at': get_token_expiry_datetime(token).isoformat(),
                'user': UserSummarySerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutAPIView(APIView):
    """Invalidate the authenticated user's DRF token (and web session if present)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        if hasattr(request, '_request') and request._request.session.session_key:
            auth_logout(request._request)
        return Response(
            {'message': 'Logged out successfully.'},
            status=status.HTTP_200_OK,
        )


class CurrentUserAPIView(APIView):
    """Return the currently authenticated user's profile summary."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSummarySerializer(request.user).data, status=status.HTTP_200_OK)

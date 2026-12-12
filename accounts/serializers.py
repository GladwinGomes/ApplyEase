"""DRF serializers for ApplyEase authentication endpoints."""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User


class UserSummarySerializer(serializers.ModelSerializer):
    """Public-safe representation of a User record (never exposes password_hash)."""

    class Meta:
        model = User
        fields = ('user_id', 'full_name', 'email', 'role', 'email_verified', 'created_at')
        read_only_fields = fields


class SignupSerializer(serializers.Serializer):
    """Validates signup input for POST /api/auth/signup/."""

    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    confirm_password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        style={'input_type': 'password'},
    )

    def validate_full_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Full name cannot be blank.')
        return cleaned

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError('An account with this email address already exists.')
        return normalized

    def validate(self, attrs: dict) -> dict:
        password = attrs.get('password', '')
        confirm_password = attrs.get('confirm_password')

        if confirm_password is not None and password != confirm_password:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})

        candidate_user = User(
            email=attrs.get('email', ''),
            full_name=attrs.get('full_name', ''),
        )
        try:
            validate_password(password, user=candidate_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)})

        return attrs


class VerifyEmailSerializer(serializers.Serializer):
    """Validates email verification token passed in POST /api/auth/verify-email/ body."""

    token = serializers.CharField(trim_whitespace=True)

    def validate_token(self, value: str) -> str:
        if not value:
            raise serializers.ValidationError('Verification token is required.')
        return value


class LoginSerializer(serializers.Serializer):
    """Validates login credentials for POST /api/auth/login/."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

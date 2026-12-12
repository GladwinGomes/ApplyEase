"""
Database model for ApplyEase users.

Maps directly to the `users` table defined in the ApplyEase ER diagram,
with supporting fields required for email verification and Django authentication.
"""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Custom manager for creating Applicant and Administrator accounts using email."""

    def create_user(self, email: str, full_name: str, password: str | None = None, **extra_fields):
        """Create and save a regular user with a hashed password."""
        if not email:
            raise ValueError('An email address is required.')
        if not full_name or not full_name.strip():
            raise ValueError('Full name is required.')

        normalized_email = self.normalize_email(email).strip().lower()
        extra_fields.setdefault('role', User.ROLE_APPLICANT)
        extra_fields.setdefault('email_verified', False)
        extra_fields.setdefault('is_active', True)

        user = self.model(
            email=normalized_email,
            full_name=full_name.strip(),
            **extra_fields,
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, full_name: str, password: str | None = None, **extra_fields):
        """Create and save an Administrator account via Django CLI."""
        extra_fields['role'] = User.ROLE_ADMIN
        extra_fields['email_verified'] = True
        extra_fields['is_active'] = True

        if not password:
            raise ValueError('Administrators must have a password.')

        return self.create_user(email=email, full_name=full_name, password=password, **extra_fields)


class User(AbstractBaseUser):
    """
    Custom User model mapped to the `users` table.

    Core ER diagram columns:
    - user_id, full_name, email, password_hash, role, created_at
    Supporting authentication columns:
    - email_verified (required by synopsis email verification flow)
    - is_active, last_login (required by Django's authentication backend)
    """

    ROLE_APPLICANT = 'applicant'
    ROLE_ADMIN = 'admin'
    ROLE_CHOICES = [
        (ROLE_APPLICANT, 'Applicant'),
        (ROLE_ADMIN, 'Administrator'),
    ]

    user_id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=150)
    email = models.EmailField(max_length=254, unique=True)
    password = models.CharField(max_length=128, db_column='password_hash')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_APPLICANT)
    email_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        ordering = ['-created_at']
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self) -> str:
        return f'{self.full_name} ({self.email})'

    @property
    def is_applicant(self) -> bool:
        """Return True if this user has the Applicant role."""
        return self.role == self.ROLE_APPLICANT

    @property
    def is_admin(self) -> bool:
        """Return True if this user has the Administrator role."""
        return self.role == self.ROLE_ADMIN

    @property
    def is_staff(self) -> bool:
        """Allow Administrator role users to access Django Admin without an extra DB column."""
        return self.role == self.ROLE_ADMIN

    def has_perm(self, perm: str, obj=None) -> bool:
        """Grant Django Admin permissions only to active Administrators."""
        return self.is_active and self.role == self.ROLE_ADMIN

    def has_module_perms(self, app_label: str) -> bool:
        """Grant Django Admin module visibility only to active Administrators."""
        return self.is_active and self.role == self.ROLE_ADMIN

"""Django Admin registration for the custom User model."""

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField

from .models import User


class UserCreationAdminForm(forms.ModelForm):
    """Admin form for creating a new user with hashed password."""

    password = forms.CharField(label='Password', widget=forms.PasswordInput)
    confirm_password = forms.CharField(label='Confirm Password', widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('email', 'full_name', 'role', 'email_verified', 'is_active')

    def clean_confirm_password(self):
        password = self.cleaned_data.get('password')
        confirm_password = self.cleaned_data.get('confirm_password')
        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError('Passwords do not match.')
        return confirm_password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class UserChangeAdminForm(forms.ModelForm):
    """Admin form for editing an existing user without exposing plain-text passwords."""

    password = ReadOnlyPasswordHashField(
        label='Password Hash',
        help_text='Raw passwords are never stored. Passwords are stored as secure PBKDF2 hashes.',
    )

    class Meta:
        model = User
        fields = ('email', 'full_name', 'password', 'role', 'email_verified', 'is_active')


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Custom Django Admin configuration for the `users` table."""

    form = UserChangeAdminForm
    add_form = UserCreationAdminForm

    list_display = ('user_id', 'full_name', 'email', 'role', 'email_verified', 'is_active', 'created_at')
    list_filter = ('role', 'email_verified', 'is_active')
    search_fields = ('full_name', 'email')
    ordering = ('-created_at',)
    readonly_fields = ('user_id', 'created_at', 'last_login')
    filter_horizontal = ()

    fieldsets = (
        ('Account Credentials', {'fields': ('user_id', 'email', 'password')}),
        ('Personal Info', {'fields': ('full_name',)}),
        ('Role & Status', {'fields': ('role', 'email_verified', 'is_active')}),
        ('Timestamps', {'fields': ('created_at', 'last_login')}),
    )

    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': ('email', 'full_name', 'role', 'password', 'confirm_password', 'email_verified', 'is_active'),
            },
        ),
    )

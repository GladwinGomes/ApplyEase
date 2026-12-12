"""Django forms for ApplyEase authentication web pages."""

from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import User


class SignupForm(forms.Form):
    """Web registration form collecting full name, email, password, and confirmation."""

    full_name = forms.CharField(
        max_length=150,
        label='Full Name',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Enter your full name',
                'autocomplete': 'name',
                'required': True,
            }
        ),
    )
    email = forms.EmailField(
        max_length=254,
        label='Email Address',
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'name@example.com',
                'autocomplete': 'email',
                'required': True,
            }
        ),
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Minimum 8 characters',
                'autocomplete': 'new-password',
                'required': True,
            }
        ),
    )
    confirm_password = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Re-enter your password',
                'autocomplete': 'new-password',
                'required': True,
            }
        ),
    )

    def clean_full_name(self) -> str:
        full_name = self.cleaned_data['full_name'].strip()
        if not full_name:
            raise forms.ValidationError('Full name cannot be blank.')
        return full_name

    def clean_email(self) -> str:
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', 'Passwords do not match.')

        if password:
            candidate_user = User(
                email=cleaned_data.get('email', ''),
                full_name=cleaned_data.get('full_name', ''),
            )
            try:
                validate_password(password, user=candidate_user)
            except forms.ValidationError as exc:
                self.add_error('password', exc)

        return cleaned_data


class LoginForm(forms.Form):
    """Web login form collecting email and password."""

    email = forms.EmailField(
        max_length=254,
        label='Email Address',
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'name@example.com',
                'autocomplete': 'email',
                'required': True,
            }
        ),
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Enter your password',
                'autocomplete': 'current-password',
                'required': True,
            }
        ),
    )

    def clean_email(self) -> str:
        return self.cleaned_data['email'].strip().lower()

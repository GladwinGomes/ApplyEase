"""Tests for ApplyEase Module 1: Registration and Email Verification."""

from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import User
from .tokens import generate_email_verification_token


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RegistrationAPITests(APITestCase):
    """Tests for POST /api/auth/signup/, hashing, validation, and rate limiting."""

    def setUp(self):
        cache.clear()
        self.signup_url = reverse('accounts_api:signup')

    def tearDown(self):
        cache.clear()

    def test_signup_creates_unverified_applicant_with_hashed_password(self):
        payload = {
            'full_name': 'Priya Sharma',
            'email': 'Priya.Sharma@Example.com',
            'password': 'StrongPassword!2026',
            'confirm_password': 'StrongPassword!2026',
        }
        response = self.client.post(self.signup_url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.count(), 1)

        user = User.objects.get(email='priya.sharma@example.com')
        self.assertEqual(user.full_name, 'Priya Sharma')
        self.assertEqual(user.role, User.ROLE_APPLICANT)
        self.assertFalse(user.email_verified)
        self.assertTrue(user.is_active)
        self.assertNotEqual(user.password, payload['password'])
        self.assertTrue(user.password.startswith('pbkdf2_sha256$'))
        self.assertTrue(user.check_password(payload['password']))
        self.assertNotIn('password', response.data['user'])
        self.assertNotIn('password_hash', response.data['user'])

        # Verification email dispatched
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['priya.sharma@example.com'])
        self.assertIn('/verify-email/', mail.outbox[0].body)

    def test_signup_ignores_client_supplied_role_and_email_verified(self):
        payload = {
            'full_name': 'Sneha Patel',
            'email': 'sneha@example.com',
            'password': 'StrongPassword!2026',
            'confirm_password': 'StrongPassword!2026',
            'role': 'admin',
            'email_verified': True,
        }
        response = self.client.post(self.signup_url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email='sneha@example.com')
        self.assertEqual(user.role, User.ROLE_APPLICANT)
        self.assertFalse(user.email_verified)

    def test_signup_rejects_duplicate_email_case_insensitively(self):
        User.objects.create_user(
            email='duplicate@example.com',
            full_name='Existing User',
            password='StrongPassword!2026',
        )
        payload = {
            'full_name': 'New User',
            'email': 'DUPLICATE@example.com',
            'password': 'AnotherStrong!2026',
            'confirm_password': 'AnotherStrong!2026',
        }
        response = self.client.post(self.signup_url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_signup_rejects_weak_password_and_mismatched_confirmation(self):
        weak_payload = {
            'full_name': 'Test User',
            'email': 'weak@example.com',
            'password': '123',
            'confirm_password': '123',
        }
        weak_response = self.client.post(self.signup_url, weak_payload, format='json')
        self.assertEqual(weak_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', weak_response.data)

        mismatch_payload = {
            'full_name': 'Test User',
            'email': 'mismatch@example.com',
            'password': 'StrongPassword!2026',
            'confirm_password': 'DifferentPassword!2026',
        }
        mismatch_response = self.client.post(self.signup_url, mismatch_payload, format='json')
        self.assertEqual(mismatch_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('confirm_password', mismatch_response.data)
        self.assertEqual(User.objects.count(), 0)

    @override_settings(SIGNUP_RATE_LIMIT='2/m')
    @patch('django_ratelimit.core.time.time', return_value=1_700_000_000.0)
    def test_signup_api_rate_limiting(self, _mock_time):
        for idx in range(2):
            response = self.client.post(
                self.signup_url,
                {
                    'full_name': f'User {idx}',
                    'email': f'user{idx}@example.com',
                    'password': 'StrongPassword!2026',
                    'confirm_password': 'StrongPassword!2026',
                },
                format='json',
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        blocked_response = self.client.post(
            self.signup_url,
            {
                'full_name': 'User Blocked',
                'email': 'blocked@example.com',
                'password': 'StrongPassword!2026',
                'confirm_password': 'StrongPassword!2026',
            },
            format='json',
        )
        self.assertEqual(blocked_response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(User.objects.count(), 2)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class EmailVerificationAPITests(APITestCase):
    """Tests for POST /api/auth/verify-email/, security against GET, and expiry."""

    def setUp(self):
        cache.clear()
        self.verify_url = reverse('accounts_api:verify-email')
        self.user = User.objects.create_user(
            email='verify@example.com',
            full_name='Verify User',
            password='StrongPassword!2026',
        )

    def tearDown(self):
        cache.clear()

    def test_get_request_to_verify_api_does_not_verify_user(self):
        response = self.client.get(self.verify_url)
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)

    def test_post_verify_email_with_valid_token_marks_user_verified(self):
        token = generate_email_verification_token(self.user)

        response = self.client.post(self.verify_url, {'token': token}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['verified'])
        self.assertEqual(response.data['status'], 'verified')

        self.user.refresh_from_db()
        self.assertTrue(self.user.email_verified)

        # Repeated POST stays idempotent
        second_response = self.client.post(self.verify_url, {'token': token}, format='json')
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.data['status'], 'already_verified')

    def test_post_verify_email_rejects_tampered_token(self):
        token = generate_email_verification_token(self.user) + 'tampered'

        response = self.client.post(self.verify_url, {'token': token}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data['verified'])
        self.assertEqual(response.data['status'], 'invalid')

        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)

    @override_settings(EMAIL_VERIFICATION_EXPIRY_HOURS=1)
    def test_post_verify_email_respects_configurable_expiry(self):
        created_at = timezone.now() - timedelta(hours=2)
        with patch('django.core.signing.time.time', return_value=created_at.timestamp()):
            expired_token = generate_email_verification_token(self.user)

        response = self.client.post(self.verify_url, {'token': expired_token}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data['verified'])
        self.assertEqual(response.data['status'], 'expired')

        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)

    @override_settings(VERIFY_EMAIL_RATE_LIMIT='2/m')
    @patch('django_ratelimit.core.time.time', return_value=1_700_000_000.0)
    def test_verify_email_api_rate_limiting(self, _mock_time):
        for _ in range(2):
            resp = self.client.post(self.verify_url, {'token': 'invalid-token'}, format='json')
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        token = generate_email_verification_token(self.user)
        blocked_resp = self.client.post(self.verify_url, {'token': token}, format='json')
        self.assertEqual(blocked_resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RegistrationAndVerificationWebViewTests(TestCase):
    """Tests for Bootstrap 5 web signup and two-step GET/POST email verification."""

    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_web_signup_and_two_step_verification_flow(self):
        signup_url = reverse('accounts:signup')

        get_response = self.client.get(signup_url)
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, 'Create Your Account')

        post_response = self.client.post(
            signup_url,
            {
                'full_name': 'Aarav Mehta',
                'email': 'aarav@example.com',
                'password': 'StrongPassword!2026',
                'confirm_password': 'StrongPassword!2026',
            },
        )
        self.assertEqual(post_response.status_code, 201)
        user = User.objects.get(email='aarav@example.com')
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)

        token = generate_email_verification_token(user)
        verify_url = reverse('accounts:verify-email', kwargs={'token': token})

        # Step 1: GET shows confirmation page and MUST NOT verify the user
        confirm_page_response = self.client.get(verify_url)
        self.assertEqual(confirm_page_response.status_code, 200)
        self.assertContains(confirm_page_response, 'Confirm Your Email Address')
        self.assertContains(confirm_page_response, 'Verify Email Address')
        user.refresh_from_db()
        self.assertFalse(user.email_verified)

        # Step 2: Explicit POST verifies the user
        confirm_post_response = self.client.post(verify_url)
        self.assertEqual(confirm_post_response.status_code, 200)
        self.assertContains(confirm_post_response, 'Verification Complete')
        user.refresh_from_db()
        self.assertTrue(user.email_verified)

    def test_web_verify_rejects_invalid_and_expired_tokens_without_verifying(self):
        user = User.objects.create_user(
            email='unverified@example.com',
            full_name='Unverified User',
            password='StrongPassword!2026',
        )
        bad_url = reverse('accounts:verify-email', kwargs={'token': 'bad-token'})
        bad_get = self.client.get(bad_url)
        self.assertEqual(bad_get.status_code, 400)
        self.assertContains(bad_get, 'Unable to Verify Email', status_code=400)

        with override_settings(EMAIL_VERIFICATION_EXPIRY_HOURS=1):
            old_ts = timezone.now() - timedelta(hours=2)
            with patch('django.core.signing.time.time', return_value=old_ts.timestamp()):
                expired_token = generate_email_verification_token(user)
            expired_url = reverse('accounts:verify-email', kwargs={'token': expired_token})
            expired_get = self.client.get(expired_url)
            self.assertEqual(expired_get.status_code, 400)
            self.assertContains(expired_get, 'expired', status_code=400)

        user.refresh_from_db()
        self.assertFalse(user.email_verified)

    @override_settings(SIGNUP_RATE_LIMIT='2/m')
    @patch('django_ratelimit.core.time.time', return_value=1_700_000_000.0)
    def test_web_signup_rate_limiting(self, _mock_time):
        signup_url = reverse('accounts:signup')
        for idx in range(2):
            resp = self.client.post(
                signup_url,
                {
                    'full_name': f'Web User {idx}',
                    'email': f'webuser{idx}@example.com',
                    'password': 'StrongPassword!2026',
                    'confirm_password': 'StrongPassword!2026',
                },
            )
            self.assertEqual(resp.status_code, 201)

        blocked = self.client.post(
            signup_url,
            {
                'full_name': 'Web Blocked',
                'email': 'webblocked@example.com',
                'password': 'StrongPassword!2026',
                'confirm_password': 'StrongPassword!2026',
            },
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, 'Too many registration attempts', status_code=429)


class LoginLogoutAPITests(APITestCase):
    """Tests for API login, logout, expiring token auth, and error handling."""

    def setUp(self):
        cache.clear()
        self.login_url = reverse('accounts_api:login')
        self.logout_url = reverse('accounts_api:logout')
        self.me_url = reverse('accounts_api:me')
        self.password = 'StrongPassword!2026'
        self.verified_user = User.objects.create_user(
            email='verified@example.com',
            full_name='Verified Applicant',
            password=self.password,
            email_verified=True,
            is_active=True,
        )
        self.unverified_user = User.objects.create_user(
            email='unverified@example.com',
            full_name='Unverified Applicant',
            password=self.password,
            email_verified=False,
            is_active=True,
        )
        self.inactive_user = User.objects.create_user(
            email='inactive@example.com',
            full_name='Inactive Applicant',
            password=self.password,
            email_verified=True,
            is_active=False,
        )

    def tearDown(self):
        cache.clear()

    def test_api_login_success_returns_token_and_user_info(self):
        response = self.client.post(
            self.login_url,
            {'email': 'VERIFIED@example.com', 'password': self.password},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertIn('expires_at', response.data)
        self.assertEqual(response.data['user']['email'], 'verified@example.com')
        self.assertEqual(response.data['user']['role'], User.ROLE_APPLICANT)
        self.assertNotIn('password', response.data['user'])
        self.assertNotIn('password_hash', response.data['user'])

        self.verified_user.refresh_from_db()
        self.assertIsNotNone(self.verified_user.last_login)
        self.assertTrue(Token.objects.filter(user=self.verified_user, key=response.data['token']).exists())

    def test_api_login_rejects_invalid_credentials(self):
        bad_pw = self.client.post(
            self.login_url,
            {'email': 'verified@example.com', 'password': 'WrongPassword!1'},
            format='json',
        )
        self.assertEqual(bad_pw.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(bad_pw.data['detail'], 'Invalid email or password.')

        unknown = self.client.post(
            self.login_url,
            {'email': 'nobody@example.com', 'password': self.password},
            format='json',
        )
        self.assertEqual(unknown.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(unknown.data['detail'], 'Invalid email or password.')

    def test_api_login_blocks_unverified_and_inactive_users(self):
        unverified_resp = self.client.post(
            self.login_url,
            {'email': 'unverified@example.com', 'password': self.password},
            format='json',
        )
        self.assertEqual(unverified_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn('verify your email', unverified_resp.data['detail'].lower())
        self.assertFalse(Token.objects.filter(user=self.unverified_user).exists())

        inactive_resp = self.client.post(
            self.login_url,
            {'email': 'inactive@example.com', 'password': self.password},
            format='json',
        )
        self.assertEqual(inactive_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn('deactivated', inactive_resp.data['detail'].lower())
        self.assertFalse(Token.objects.filter(user=self.inactive_user).exists())

    def test_token_authentication_protects_and_allows_me_endpoint(self):
        unauth_resp = self.client.get(self.me_url)
        self.assertEqual(unauth_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        login_resp = self.client.post(
            self.login_url,
            {'email': 'verified@example.com', 'password': self.password},
            format='json',
        )
        token_key = login_resp.data['token']

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token_key}')
        me_resp = self.client.get(self.me_url)
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data['email'], 'verified@example.com')

        # Deactivating user invalidates active token usage
        self.verified_user.is_active = False
        self.verified_user.save(update_fields=['is_active'])
        blocked_resp = self.client.get(self.me_url)
        self.assertEqual(blocked_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(API_TOKEN_EXPIRY_HOURS=2)
    def test_expiring_token_authentication_rejects_and_deletes_expired_token(self):
        login_resp = self.client.post(
            self.login_url,
            {'email': 'verified@example.com', 'password': self.password},
            format='json',
        )
        token_key = login_resp.data['token']

        # Backdate token creation beyond configurable expiry window
        expired_time = timezone.now() - timedelta(hours=3)
        Token.objects.filter(key=token_key).update(created=expired_time)

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token_key}')
        resp = self.client.get(self.me_url)
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('expired', str(resp.data['detail']).lower())
        self.assertFalse(Token.objects.filter(key=token_key).exists())

    def test_api_logout_deletes_token_and_revokes_access(self):
        unauth_logout = self.client.post(self.logout_url)
        self.assertEqual(unauth_logout.status_code, status.HTTP_401_UNAUTHORIZED)

        login_resp = self.client.post(
            self.login_url,
            {'email': 'verified@example.com', 'password': self.password},
            format='json',
        )
        token_key = login_resp.data['token']
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token_key}')

        logout_resp = self.client.post(self.logout_url)
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(Token.objects.filter(key=token_key).exists())

        after_resp = self.client.get(self.me_url)
        self.assertEqual(after_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    @override_settings(LOGIN_RATE_LIMIT='2/m')
    @patch('django_ratelimit.core.time.time', return_value=1_700_000_000.0)
    def test_api_login_rate_limiting(self, _mock_time):
        for _ in range(2):
            resp = self.client.post(
                self.login_url,
                {'email': 'verified@example.com', 'password': 'WrongPassword!1'},
                format='json',
            )
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        blocked_resp = self.client.post(
            self.login_url,
            {'email': 'verified@example.com', 'password': self.password},
            format='json',
        )
        self.assertEqual(blocked_resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class LoginLogoutWebViewTests(TestCase):
    """Tests for Bootstrap 5 session login, logout, and protected dashboard route."""

    def setUp(self):
        cache.clear()
        self.login_url = reverse('accounts:login')
        self.logout_url = reverse('accounts:logout')
        self.dashboard_url = reverse('accounts:dashboard')
        self.password = 'StrongPassword!2026'
        self.verified_user = User.objects.create_user(
            email='webverified@example.com',
            full_name='Web Applicant',
            password=self.password,
            email_verified=True,
            is_active=True,
        )
        self.unverified_user = User.objects.create_user(
            email='webunverified@example.com',
            full_name='Web Unverified',
            password=self.password,
            email_verified=False,
            is_active=True,
        )
        self.inactive_user = User.objects.create_user(
            email='webinactive@example.com',
            full_name='Web Inactive',
            password=self.password,
            email_verified=True,
            is_active=False,
        )

    def tearDown(self):
        cache.clear()

    def test_dashboard_requires_authentication(self):
        resp = self.client.get(self.dashboard_url)
        self.assertRedirects(resp, f'{self.login_url}?next={self.dashboard_url}')

    def test_web_login_and_logout_session_lifecycle(self):
        get_resp = self.client.get(self.login_url)
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'Welcome Back')

        login_resp = self.client.post(
            self.login_url,
            {'email': 'webverified@example.com', 'password': self.password},
        )
        self.assertRedirects(login_resp, self.dashboard_url)
        self.assertIn('_auth_user_id', self.client.session)

        dash_resp = self.client.get(self.dashboard_url)
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, 'Web Applicant')

        # GET logout must not log out
        get_logout = self.client.get(self.logout_url)
        self.assertEqual(get_logout.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

        # POST logout terminates session
        post_logout = self.client.post(self.logout_url)
        self.assertRedirects(post_logout, self.login_url)
        self.assertNotIn('_auth_user_id', self.client.session)

        # Protected route redirects after logout
        after_resp = self.client.get(self.dashboard_url)
        self.assertRedirects(after_resp, f'{self.login_url}?next={self.dashboard_url}')

    def test_web_login_blocks_invalid_unverified_and_inactive_users(self):
        bad_resp = self.client.post(
            self.login_url,
            {'email': 'webverified@example.com', 'password': 'WrongPassword!1'},
        )
        self.assertEqual(bad_resp.status_code, 401)
        self.assertContains(bad_resp, 'Invalid email or password.', status_code=401)
        self.assertNotIn('_auth_user_id', self.client.session)

        unverified_resp = self.client.post(
            self.login_url,
            {'email': 'webunverified@example.com', 'password': self.password},
        )
        self.assertEqual(unverified_resp.status_code, 403)
        self.assertContains(unverified_resp, 'verify your email address', status_code=403)
        self.assertNotIn('_auth_user_id', self.client.session)

        inactive_resp = self.client.post(
            self.login_url,
            {'email': 'webinactive@example.com', 'password': self.password},
        )
        self.assertEqual(inactive_resp.status_code, 403)
        self.assertContains(inactive_resp, 'deactivated', status_code=403)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_web_login_blocks_unsafe_next_redirect(self):
        resp = self.client.post(
            self.login_url,
            {
                'email': 'webverified@example.com',
                'password': self.password,
                'next': 'https://evil.example.com/phish',
            },
        )
        self.assertRedirects(resp, self.dashboard_url)

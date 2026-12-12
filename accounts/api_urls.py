"""REST API URL routes for /api/auth/* endpoints."""

from django.urls import path

from . import views

app_name = 'accounts_api'

urlpatterns = [
    path('signup/', views.SignupAPIView.as_view(), name='signup'),
    path('verify-email/', views.VerifyEmailAPIView.as_view(), name='verify-email'),
    path('login/', views.LoginAPIView.as_view(), name='login'),
    path('logout/', views.LogoutAPIView.as_view(), name='logout'),
    path('me/', views.CurrentUserAPIView.as_view(), name='me'),
]

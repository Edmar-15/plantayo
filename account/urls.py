# account/urls.py
from django.urls import path
from . import views
from forum import views as forum

urlpatterns = [
    # Authentication
    path('register/', views.register_view, name='register'),
    path('verify-email/', views.verify_email, name='verify_email'),
    path('resend-otp/', views.resend_otp_view, name='resend_otp'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Password reset flow
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('verify-reset-otp/', views.verify_reset_otp, name='verify_reset_otp'),
    path('set-new-password/', views.set_new_password, name='set_new_password'),

    # Profile Management
    path('profile/', views.profile_view, name='profile'),
    path('profile/update/', views.update_profile_field, name='update_profile_field'),
    path('profile/update-image/', views.update_profile_image, name='update_profile_image'),
    path('profile/update-username/', views.update_username, name='update_username'),

    # Misc / Monitoring
    path('healthz/', views.health_check, name='health_check'),   # D‑2
    path('privacy/', views.privacy_notice, name='privacy_notice'),  # C‑1

    # Home page (forum)
    path('', forum.home, name='home'),
]

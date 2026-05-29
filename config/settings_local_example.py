"""
Example template for the project's local settings.

1. Copy this file to `settings_local.py`
2. Fill in the real values.
3. **Never** commit the resulting `settings_local.py`.
"""

# -----------------------------------------------------------------
# Core security
# -----------------------------------------------------------------
SECRET_KEY = "your-secret-key-here"
DEBUG = True

# -----------------------------------------------------------------
# Hosts
# -----------------------------------------------------------------
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# -----------------------------------------------------------------
# Database
# -----------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",   
        "NAME": "your_database_name",
        "USER": "your_database_user",
        "PASSWORD": "your_database_password",
        "HOST": "localhost",
        "PORT": "3306",
    }
}

# -----------------------------------------------------------------
# Email credentials
# -----------------------------------------------------------------
EMAIL_HOST_USER = "your-email@example.com"
EMAIL_HOST_PASSWORD = "your-email-password"

# -----------------------------------------------------------------
# WebPush VAPID keys (generate on https://web-push-book.github.io)
# -----------------------------------------------------------------
WEBPUSH_SETTINGS = {
    "VAPID_PUBLIC_KEY": "your-vapid-public-key",
    "VAPID_PRIVATE_KEY": "your-vapid-private-key",
    "VAPID_ADMIN_EMAIL": "admin@example.com",
}

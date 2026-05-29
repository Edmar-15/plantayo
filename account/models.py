# account/models.py
import random
import hashlib
from datetime import timedelta

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models.signals import post_save
from django.dispatch import receiver

# -----------------------------------------------------------------
# OPTIONAL ENCRYPTION – fallback to a no‑op if django‑cryptography
# is unavailable (Option A)
# -----------------------------------------------------------------
try:
    from django_cryptography.fields import encrypt   # real encryption (won’t work with Django 6)
except Exception:  # ImportError, AttributeError, etc.
    # Define a dummy encrypt() that simply returns the field unchanged.
    def encrypt(field):
        """Fallback – does NOT encrypt, returns the field unchanged."""
        return field


# -----------------------------------------------------------------
# EMAIL VERIFICATION – OTP stored as a hash (B‑2, C‑3)
# -----------------------------------------------------------------
class EmailVerification(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    otp_hash = models.CharField(max_length=128, blank=True)   # hashed OTP
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    # optional checksum for integrity (D‑5, optional)
    checksum = models.CharField(max_length=64, blank=True)

    def generate_otp(self):
        """Create a fresh 6‑digit OTP, store its hash, return the plain OTP."""
        otp = f"{random.randint(100000, 999999)}"
        # Argon2 / PBKDF2 hash (uses the PASSWORD_HASHERS you configured)
        from django.contrib.auth.hashers import make_password
        self.otp_hash = make_password(otp)
        self.is_verified = False
        self.is_used = False
        self.created_at = timezone.now()
        self.save()
        self._update_checksum()
        return otp   # the plain OTP is only used for the console e‑mail

    def check_otp(self, raw_otp):
        """Validate a raw OTP against the stored hash."""
        from django.contrib.auth.hashers import check_password
        return check_password(raw_otp, self.otp_hash)

    def is_valid(self):
        """OTP is valid for 5 minutes and not already used."""
        if self.is_used or self.is_verified:
            return False
        expiry = self.created_at + timedelta(minutes=5)
        return timezone.now() < expiry

    def mark_as_used(self):
        self.is_used = True
        self.is_verified = True
        self.save()
        self._update_checksum()

    def invalidate(self):
        self.is_used = True
        self.save()
        self._update_checksum()

    # -----------------------------------------------------------------
    # integrity checksum (optional)
    # -----------------------------------------------------------------
    def _update_checksum(self):
        data = f"{self.user_id}{self.otp_hash}{self.is_verified}{self.created_at}{self.is_used}"
        self.checksum = hashlib.sha256(data.encode()).hexdigest()
        self.save(update_fields=['checksum'])


# -----------------------------------------------------------------
# USER PROFILE
# -----------------------------------------------------------------
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    bio = models.TextField(max_length=500, blank=True, null=True)

    # Encrypted (or plain‑text fallback) fields
    phone = encrypt(models.CharField(max_length=15, blank=True, null=True))
    address = encrypt(models.CharField(max_length=255, blank=True, null=True))

    profile_picture = models.ImageField(
        upload_to='profile_pics',
        blank=True,
        default='profile_pics/default.png'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Consent flag – set during registration (C‑1, C‑2)
    consented = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    class Meta:
        verbose_name = 'Profile'
        verbose_name_plural = 'Profiles'


# -----------------------------------------------------------------
# AUTO‑CREATE PROFILE on User creation
# -----------------------------------------------------------------
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()

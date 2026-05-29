# account/views.py
import json
import logging
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .forms import RegisterForm
from .models import EmailVerification, Profile
from django.contrib.auth.models import User

# -----------------------------------------------------------------
# Logger – writes to logs/account.log (Requirement D‑3)
# -----------------------------------------------------------------
logger = logging.getLogger('account')


# -----------------------------------------------------------------
# HEALTH‑CHECK (Requirement D‑2)
# -----------------------------------------------------------------
def health_check(request):
    return JsonResponse({'status': 'ok'})


# -----------------------------------------------------------------
# PRIVACY NOTICE (Requirement C‑1)
# -----------------------------------------------------------------
def privacy_notice(request):
    return render(request, "account/privacy.html")


# -----------------------------------------------------------------
# REGISTER
# -----------------------------------------------------------------
def register_view(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if not form.is_valid():
            for field, errors in form.errors.items():
                for err in errors:
                    messages.error(request, f"{field}: {err}", extra_tags='auth_app')
            return redirect('register')

        cd = form.cleaned_data

        # Create an **inactive** user – they must verify OTP first
        user = User.objects.create_user(
            username=cd['username'],
            email=cd['email'],
            password=cd['password'],
            is_active=False,
        )

        # Store consent flag on the profile
        user.profile.consented = cd['consent']
        user.profile.save()

        # OTP generation (hashed)
        verification = EmailVerification.objects.create(user=user)
        otp = verification.generate_otp()

        send_mail(
            "Email Verification OTP",
            f"Your OTP is: {otp}",
            None,
            [cd['email']],
            fail_silently=False,
        )

        request.session['verification_user_id'] = user.id
        logger.info("New user registered: %s (email=%s)", user.username, user.email)
        messages.success(
            request,
            "Registration successful – OTP code has been sent.",
            extra_tags='auth_app')
        return redirect('verify_email')
    else:
        form = RegisterForm()
    return render(request, "account/register.html", {"form": form})


# -----------------------------------------------------------------
# RESEND OTP
# -----------------------------------------------------------------
@require_http_methods(["POST"])
def resend_otp_view(request):
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    user_id = request.session.get('verification_user_id')

    if not user_id:
        if is_ajax:
            return JsonResponse({'success': False, 'error': 'Session expired. Please register again.'})
        messages.error(request, "Session expired. Please register again.", extra_tags='auth_app')
        return redirect('register')

    try:
        user = User.objects.get(id=user_id, is_active=False)
        verification = EmailVerification.objects.get(user=user)

        # -------------------------------------------------------------
        # 5‑minute OTP expiry
        # -------------------------------------------------------------
        if verification.is_valid():
            expiry = verification.created_at + timedelta(minutes=5)
            remaining = int((expiry - timezone.now()).total_seconds())
            minutes, seconds = divmod(remaining, 60)
            msg = f'Please wait {minutes}:{seconds:02d} before requesting a new OTP.'
            if is_ajax:
                return JsonResponse({'success': False, 'error': msg})
            messages.error(request, msg, extra_tags='auth_app')
            return redirect('verify_email')

        # -------------------------------------------------------------
        # 60‑second cooldown between **Resend** clicks
        # -------------------------------------------------------------
        last_resend = request.session.get('last_resend_time')
        if last_resend:
            try:
                last_time = (
                    timezone.datetime.fromisoformat(last_resend)
                    if isinstance(last_resend, str)
                    else last_resend
                )
                diff = (timezone.now() - last_time).total_seconds()
                if diff < 60:
                    remaining = int(60 - diff)
                    msg = f'Please wait {remaining} seconds before requesting another OTP.'
                    if is_ajax:
                        return JsonResponse({'success': False, 'error': msg})
                    messages.error(request, msg, extra_tags='auth_app')
                    return redirect('verify_email')
            except (ValueError, TypeError):
                pass

        # -------------------------------------------------------------
        # Generate a brand‑new OTP and send it
        # -------------------------------------------------------------
        otp = verification.generate_otp()
        request.session['last_resend_time'] = timezone.now().isoformat()

        send_mail(
            "New Email Verification OTP",
            f"Your new OTP is: {otp}. Valid for 5 minutes.",
            None,
            [user.email],
            fail_silently=False,
        )
        logger.info("Resent OTP for user_id=%s", user.id)

        if is_ajax:
            return JsonResponse({
                'success': True,
                'message': 'New OTP sent to your email!',
                'remaining_time': 300
            })
        messages.success(request, "New OTP sent to your email!", extra_tags='auth_app')
        return redirect('verify_email')

    except User.DoesNotExist:
        if is_ajax:
            return JsonResponse({'success': False, 'error': 'User not found. Please register again.'})
        messages.error(request, "User not found. Please register again.", extra_tags='auth_app')
        return redirect('register')
    except EmailVerification.DoesNotExist:
        if is_ajax:
            return JsonResponse({'success': False, 'error': 'Verification record not found. Please register again.'})
        messages.error(request, "Verification record not found. Please register again.", extra_tags='auth_app')
        return redirect('register')
    except Exception as e:
        logger.exception("Error while resending OTP for user_id=%s", user_id)
        if is_ajax:
            return JsonResponse({'success': False, 'error': 'An error occurred. Please try again.'})
        messages.error(request, 'An error occurred. Please try again.', extra_tags='auth_app')
        return redirect('verify_email')


# -----------------------------------------------------------------
# VERIFY EMAIL (uses hashed OTP)
# -----------------------------------------------------------------
def verify_email(request):
    user_id = request.session.get('verification_user_id')
    if not user_id:
        return redirect('register')

    try:
        user = User.objects.get(id=user_id)
        verification = EmailVerification.objects.get(user=user)
    except (User.DoesNotExist, EmailVerification.DoesNotExist):
        messages.error(request, "Invalid verification request", extra_tags='auth_app')
        return redirect('register')

    if request.method == "POST":
        otp = request.POST.get("otp")
        if verification.check_otp(otp) and verification.is_valid():
            verification.mark_as_used()
            user.is_active = True
            user.save()
            logger.info("Email verified for user_id=%s", user.id)
            messages.success(request, "Email verified successfully", extra_tags='auth_app')
            del request.session['verification_user_id']
            return redirect("login")
        else:
            if not verification.check_otp(otp):
                messages.error(request, "Invalid OTP. Please try again.", extra_tags='auth_app')
            elif not verification.is_valid():
                if verification.is_used:
                    messages.error(request, "This OTP has already been used. Please request a new one.", extra_tags='auth_app')
                else:
                    messages.error(request, "OTP has expired (5 minutes). Please request a new one.", extra_tags='auth_app')
            logger.warning("Failed email verification attempt for user_id=%s", user.id)
            return redirect('verify_email')

    return render(request, "account/verify_email.html")


# -----------------------------------------------------------------
# FORGOT PASSWORD
# -----------------------------------------------------------------
def forgot_password(request):
    if request.method == "POST":
        email = request.POST.get("email")
        try:
            user = User.objects.get(email=email)
            verification, _ = EmailVerification.objects.get_or_create(user=user)
            otp = verification.generate_otp()

            send_mail(
                "Password Reset OTP",
                f"Your OTP is: {otp}",
                None,
                [email],
                fail_silently=False,
            )
            request.session['reset_user_id'] = user.id
            logger.info("Password‑reset OTP generated for user_id=%s", user.id)
            return redirect('verify_reset_otp')
        except User.DoesNotExist:
            messages.error(request, "Email does not exist", extra_tags='auth_app')
    return render(request, "account/forgot_password.html")


# -----------------------------------------------------------------
# VERIFY RESET OTP
# -----------------------------------------------------------------
def verify_reset_otp(request):
    user_id = request.session.get('reset_user_id')
    if not user_id:
        messages.error(request, "Password reset session expired. Please try again.", extra_tags='auth_app')
        return redirect('forgot_password')

    try:
        user = User.objects.get(id=user_id)
        verification = EmailVerification.objects.get(user=user)
    except (User.DoesNotExist, EmailVerification.DoesNotExist):
        messages.error(request, "Invalid reset request. Please try again.", extra_tags='auth_app')
        return redirect('forgot_password')

    if request.method == "POST":
        otp = request.POST.get("otp")
        if verification.check_otp(otp) and verification.is_valid():
            verification.mark_as_used()
            request.session['otp_verified'] = True
            logger.info("Password‑reset OTP verified for user_id=%s", user.id)
            return redirect('set_new_password')
        else:
            if verification.is_used:
                messages.error(request, "This OTP has already been used. Please request a new one.", extra_tags='auth_app')
            elif not verification.is_valid():
                messages.error(request, "OTP has expired (5 minutes). Please request a new one.", extra_tags='auth_app')
            else:
                messages.error(request, "Invalid OTP. Please try again.", extra_tags='auth_app')
            logger.warning("Failed password‑reset OTP verification for user_id=%s", user.id)
            # Clean session so the user restarts the flow
            request.session.pop('reset_user_id', None)
            return redirect('forgot_password')
    return render(request, "account/verify_reset_otp.html")


# -----------------------------------------------------------------
# SET NEW PASSWORD
# -----------------------------------------------------------------
def set_new_password(request):
    if not request.session.get('otp_verified'):
        messages.error(request, "Please verify your OTP first.", extra_tags='auth_app')
        return redirect('forgot_password')

    user_id = request.session.get('reset_user_id')
    if not user_id:
        messages.error(request, "Session expired. Please restart the password reset process.", extra_tags='auth_app')
        return redirect('forgot_password')

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        messages.error(request, "User not found.", extra_tags='auth_app')
        return redirect('forgot_password')

    if request.method == "POST":
        password = request.POST.get("password")
        pass_confirm = request.POST.get("passwordConfirm")

        if not password:
            messages.error(request, "Password is required.", extra_tags='auth_app')
        elif len(password) < 12:
            messages.error(request, "Password must be at least 12 characters long.", extra_tags='auth_app')
        elif password != pass_confirm:
            messages.error(request, "Passwords don't match.", extra_tags='auth_app')
        else:
            user.set_password(password)
            user.save()
            logger.info("Password changed for user_id=%s", user.id)

            # clean session flags
            request.session.pop('reset_user_id', None)
            request.session.pop('otp_verified', None)

            messages.success(request, "Password reset successful! Please login with your new password.", extra_tags='auth_app')
            return redirect("login")

    return render(request, "account/set_new_password.html")


# -----------------------------------------------------------------
# LOGIN VIEW
# -----------------------------------------------------------------
def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        user = authenticate(request, email=email, password=password)

        if user is not None:
            if not user.is_active:
                # Account exists but email not verified yet – send / resend OTP
                request.session['verification_user_id'] = user.id
                try:
                    verification = EmailVerification.objects.get(user=user)

                    if not verification.is_valid():
                        otp = verification.generate_otp()
                        send_mail(
                            "Email Verification OTP",
                            f"Your OTP is: {otp}",
                            None,
                            [email],
                            fail_silently=False,
                        )
                        messages.warning(request,
                                         "Your account is not verified. A new OTP has been sent to your email.",
                                         extra_tags='auth_app')
                        logger.info("Sent new OTP for unverified user_id=%s", user.id)
                    else:
                        messages.info(request,
                                      "Please verify your email first. Check your inbox for the OTP.",
                                      extra_tags='auth_app')
                except EmailVerification.DoesNotExist:
                    verification = EmailVerification.objects.create(user=user)
                    otp = verification.generate_otp()
                    send_mail(
                        "Email Verification OTP",
                        f"Your OTP is: {otp}",
                        None,
                        [email],
                        fail_silently=False,
                    )
                    messages.info(request,
                                  "Please verify your email. OTP sent to your email.",
                                  extra_tags='auth_app')
                    logger.info("Created OTP for newly‑created verification record for user_id=%s", user.id)

                return redirect("verify_email")

            # ----------------- SUCCESSFUL login -----------------
            login(request, user)
            logger.info("User logged in: %s (IP=%s)", user.username,
                        request.META.get('REMOTE_ADDR'))

            # clean any stray verification flag
            request.session.pop('verification_user_id', None)

            if user.is_staff:
                messages.success(request,
                                 f"Welcome back, Moderator {user.username}!",
                                 extra_tags='auth_app')
                return redirect("moderator_home")

            return redirect("home")

        # ----------------- FAILED login -----------------
        messages.error(request, "Invalid email or password", extra_tags='auth_app')
        logger.warning("Failed login attempt for email=%s (IP=%s)", email,
                       request.META.get('REMOTE_ADDR'))
        return redirect("login")

    return render(request, "account/login.html")


# -----------------------------------------------------------------
# LOGOUT VIEW
# -----------------------------------------------------------------
def logout_view(request):
    logout(request)
    return redirect("login")


# -----------------------------------------------------------------
# PROFILE VIEW
# -----------------------------------------------------------------
@login_required
def profile_view(request):
    profile = request.user.profile
    context = {'profile': profile, 'user': request.user}
    return render(request, 'account/profile.html', context)


# -----------------------------------------------------------------
# UPDATE PROFILE FIELD (AJAX) – logs the change
# -----------------------------------------------------------------
@login_required
@require_http_methods(["POST"])
def update_profile_field(request):
    try:
        data = json.loads(request.body)
        field = data.get('field')
        value = data.get('value')
        user = request.user

        if field == 'bio':
            user.profile.bio = value
        elif field == 'phone':
            user.profile.phone = value
        elif field == 'address':
            user.profile.address = value
        else:
            return JsonResponse({'success': False, 'error': 'Invalid field'})

        user.profile.save()
        logger.info("User %s updated profile field %s", user.username, field)
        return JsonResponse({'success': True})
    except Exception as e:
        logger.exception("Error updating profile field")
        return JsonResponse({'success': False, 'error': str(e)})


# -----------------------------------------------------------------
# UPDATE PROFILE IMAGE (AJAX)
# -----------------------------------------------------------------
@login_required
@require_http_methods(["POST"])
def update_profile_image(request):
    try:
        if 'profile_picture' not in request.FILES:
            return JsonResponse({'success': False, 'error': 'No image provided'})

        profile = request.user.profile
        profile.profile_picture = request.FILES['profile_picture']
        profile.save()
        logger.info("User %s updated profile picture", request.user.username)

        return JsonResponse({
            'success': True,
            'image_url': profile.profile_picture.url
        })
    except Exception as e:
        logger.exception("Error uploading profile picture")
        return JsonResponse({'success': False, 'error': str(e)})


# -----------------------------------------------------------------
# UPDATE USERNAME (AJAX)
# -----------------------------------------------------------------
@login_required
@require_http_methods(["POST"])
def update_username(request):
    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()

        if not username:
            return JsonResponse({'success': False, 'error': 'Username cannot be empty'})

        if User.objects.exclude(id=request.user.id).filter(username=username).exists():
            return JsonResponse({'success': False, 'error': 'Username already taken'})

        user = request.user
        user.username = username
        user.save()
        logger.info("User %s changed username to %s", request.user.id, username)

        return JsonResponse({'success': True})
    except Exception as e:
        logger.exception("Error updating username")
        return JsonResponse({'success': False, 'error': str(e)})

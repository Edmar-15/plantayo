# account/forms.py

from django import forms
from django.contrib.auth.models import User


class RegisterForm(forms.Form):

    username = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={
            'placeholder': 'Choose a username'
        })
    )

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'placeholder': 'Enter your email address'
        })
    )

    password = forms.CharField(
        min_length=12,
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Create a password'
        }),
        help_text='At least 12 characters.'
    )

    password2 = forms.CharField(
        label='Confirm password',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Confirm your password'
        }),
        required=True
    )

    consent = forms.BooleanField(
        required=True,
        label='I have read and agree to the Privacy Notice'
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['username'].widget.attrs.update({
            'class': 'auth-input'
        })

        self.fields['email'].widget.attrs.update({
            'class': 'auth-input'
        })

        self.fields['password'].widget.attrs.update({
            'class': 'auth-input'
        })

        self.fields['password2'].widget.attrs.update({
            'class': 'auth-input'
        })

    # ---- validation helpers -----------------------------------

    def clean_username(self):
        username = self.cleaned_data['username']

        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('Username already taken.')

        return username

    def clean_email(self):
        email = self.cleaned_data['email']

        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('Email already registered.')

        return email

    def clean(self):
        cleaned = super().clean()

        pw1 = cleaned.get('password')
        pw2 = cleaned.get('password2')

        if pw1 and pw2 and pw1 != pw2:
            raise forms.ValidationError('Passwords do not match.')

        return cleaned
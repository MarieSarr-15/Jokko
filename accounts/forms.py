"""Formulaires comptes Jokkoo."""
from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction

from .models import Utilisateur
from .pseudos import nouveau_pseudo


class InscriptionForm(forms.ModelForm):
    """Email et mot de passe : le site donne le pseudo."""

    password = forms.CharField(
        label='Mot de passe',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control', 'placeholder': '8 caractères minimum', 'autocomplete': 'new-password'}),
    )

    class Meta:
        model = Utilisateur
        fields = ('email',)
        widgets = {
            'email': forms.EmailInput(attrs={
                'class': 'form-control', 'placeholder': 'Ton email', 'autocomplete': 'email'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if Utilisateur.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Cet email a déjà un compte. Connecte-toi.')
        return email

    def clean_password(self):
        password = self.cleaned_data['password']
        validate_password(password)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        for essai in range(5):
            user.pseudonyme = user.username = nouveau_pseudo()
            try:
                with transaction.atomic():
                    user.save()
                return user
            except IntegrityError:  # pseudo pris au même instant
                if essai == 4:
                    raise


class ConnexionForm(AuthenticationForm):
    """Connexion par email (ou pseudo)."""

    username = forms.CharField(
        label='Email',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ton email', 'autocomplete': 'username'}),
    )
    password = forms.CharField(
        label='Mot de passe',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Mot de passe', 'autocomplete': 'current-password'}),
    )

    def clean(self):
        username = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')
        if username and password:
            user = authenticate(self.request, username=username, password=password)
            if user is None:
                # Essayer via email
                u = Utilisateur.objects.filter(email__iexact=username.strip()).first()
                user = authenticate(self.request, username=u.username, password=password) if u else None
            if user is None:
                raise forms.ValidationError('Email ou mot de passe incorrect.')
            if getattr(user, 'est_suspendu_actif', lambda: False)():
                raise forms.ValidationError('Compte suspendu. Contacte le support.')
            self.user_cache = user
            self.confirm_login_allowed(user)
        return self.cleaned_data


class MotDePasseForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

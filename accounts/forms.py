from .models import CustomUser
from django.contrib.auth.forms import AuthenticationForm
from django import forms


# class CustomAuthenticationForm(AuthenticationForm):
#     username = forms.EmailField(
#         label="E-mail",
#         widget=forms.EmailInput(attrs={
#             'placeholder': 'E-mail'
#         })
#     )

class CustomAuthenticationForm(AuthenticationForm):

    username = forms.EmailField(
        label='Email'
    )

    password = forms.CharField(
        widget=forms.PasswordInput
    )
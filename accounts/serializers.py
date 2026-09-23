from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from .rbac import actor_permission_ids
from .tokens import revoke_user_sessions_by_id


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['token_version'] = user.token_version
        token['email'] = user.email
        token['group_ids'] = list(user.groups.values_list('id', flat=True))
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = {
            'id': self.user.id,
            'email': self.user.email,
            'name': self.user.name,
            'group_ids': list(self.user.groups.values_list('id', flat=True)),
        }
        return data


class ReplayProtectedTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        raw_refresh = attrs['refresh']
        try:
            refresh = self.token_class(raw_refresh)
        except TokenError:
            self._revoke_family_if_replay(raw_refresh)
            raise

        user_id = refresh.payload.get(api_settings.USER_ID_CLAIM)
        user = None
        if user_id:
            user_model = get_user_model()
            try:
                user = user_model.objects.get(**{api_settings.USER_ID_FIELD: user_id})
            except user_model.DoesNotExist as exc:
                raise AuthenticationFailed(
                    self.error_messages['no_active_account'],
                    'no_active_account',
                ) from exc

            if not api_settings.USER_AUTHENTICATION_RULE(user):
                raise AuthenticationFailed(
                    self.error_messages['no_active_account'],
                    'no_active_account',
                )

            if refresh.get('token_version') != user.token_version:
                raise TokenError(_('Token revogado.'))

        data = {'access': str(refresh.access_token)}

        if api_settings.ROTATE_REFRESH_TOKENS:
            if api_settings.BLACKLIST_AFTER_ROTATION:
                try:
                    refresh.blacklist()
                except AttributeError:
                    pass

            refresh.set_jti()
            refresh.set_exp()
            refresh.set_iat()
            refresh.outstand()
            data['refresh'] = str(refresh)

        return data

    def _revoke_family_if_replay(self, raw_refresh):
        try:
            unverified = self.token_class(raw_refresh, verify=False)
        except TokenError:
            return

        jti = unverified.payload.get(api_settings.JTI_CLAIM)
        if not jti or not BlacklistedToken.objects.filter(token__jti=jti).exists():
            return

        user_id = unverified.payload.get(api_settings.USER_ID_CLAIM)
        if user_id:
            revoke_user_sessions_by_id(user_id)


class PermissionSerializer(serializers.ModelSerializer):
    app_label = serializers.CharField(source='content_type.app_label', read_only=True)
    model = serializers.CharField(source='content_type.model', read_only=True)

    class Meta:
        model = Permission
        fields = ['id', 'name', 'codename', 'app_label', 'model']


class GroupSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)
    permission_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Permission.objects.all(),
        source='permissions',
        write_only=True,
        required=False,
    )

    class Meta:
        model = Group
        fields = ['id', 'name', 'permissions', 'permission_ids']

    def validate_permission_ids(self, permissions):
        self._reject_escalation(permissions)
        return permissions

    def _reject_escalation(self, permissions):
        request = self.context.get('request')
        actor = getattr(request, 'user', None)
        if actor is None or not actor.is_authenticated or actor.is_superuser:
            return

        allowed = actor_permission_ids(actor)
        incoming = {permission.id for permission in permissions}
        if not incoming <= allowed:
            raise serializers.ValidationError(
                'Você não pode conceder permissões que você não possui.'
            )


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)
    groups = GroupSerializer(many=True, read_only=True)
    group_ids = serializers.PrimaryKeyRelatedField(
        source='groups',
        many=True,
        queryset=Group.objects.all(),
        required=False,
        write_only=True,
    )

    class Meta:
        model = get_user_model()
        fields = [
            'id',
            'email',
            'name',
            'password',
            'groups',
            'group_ids',
            'is_active',
            'is_staff',
            'is_superuser',
            'date_joined',
            'last_login',
        ]
        read_only_fields = ['id', 'date_joined', 'last_login']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        actor = getattr(request, 'user', None)
        if actor is None or not actor.is_superuser:
            for field_name in ('is_staff', 'is_superuser'):
                self.fields[field_name].read_only = True

    def validate_email(self, value):
        return get_user_model().objects.normalize_email(value)

    def validate_password(self, value):
        validate_password(value, self.instance)
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({'password': 'Este campo é obrigatório.'})
        self._reject_group_escalation(attrs.get('groups', serializers.empty))
        return attrs

    def _reject_group_escalation(self, groups):
        if groups is serializers.empty:
            return

        request = self.context.get('request')
        actor = getattr(request, 'user', None)
        if actor is None or not actor.is_authenticated or actor.is_superuser:
            return

        allowed = actor_permission_ids(actor)
        incoming = set(
            Permission.objects.filter(group__in=groups).values_list('id', flat=True)
        )
        if not incoming <= allowed:
            raise serializers.ValidationError({
                'group_ids': 'Você não pode atribuir um grupo com permissões que você não possui.'
            })

    def create(self, validated_data):
        password = validated_data.pop('password')
        groups = validated_data.pop('groups', None)
        user = get_user_model().objects.create_user(password=password, **validated_data)
        if groups is not None:
            user.groups.set(groups)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        groups = validated_data.pop('groups', serializers.empty)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        if groups is not serializers.empty:
            instance.groups.set(groups)
        if password:
            revoke_user_sessions_by_id(instance.pk)
        return instance


class MeSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)
    groups = GroupSerializer(many=True, read_only=True)

    class Meta:
        model = get_user_model()
        fields = ['id', 'email', 'name', 'groups', 'password']
        read_only_fields = ['id', 'email', 'groups']

    def validate_password(self, value):
        validate_password(value, self.instance)
        return value

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        if password:
            revoke_user_sessions_by_id(instance.pk)
        return instance

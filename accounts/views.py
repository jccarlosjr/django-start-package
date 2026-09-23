from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.views import (
    TokenBlacklistView as SimpleTokenBlacklistView,
    TokenObtainPairView as SimpleTokenObtainPairView,
    TokenRefreshView as SimpleTokenRefreshView,
)

from .permissions import DjangoModelPermissions
from .serializers import GroupSerializer, MeSerializer, PermissionSerializer, UserSerializer
from .throttles import LoginRateThrottle, RefreshRateThrottle


class TokenObtainPairView(SimpleTokenObtainPairView):
    throttle_classes = [LoginRateThrottle]


class TokenRefreshView(SimpleTokenRefreshView):
    throttle_classes = [RefreshRateThrottle]


class TokenBlacklistView(SimpleTokenBlacklistView):
    throttle_classes = [RefreshRateThrottle]


class UserViewSet(viewsets.ModelViewSet):
    queryset = get_user_model().objects.prefetch_related(
        'groups__permissions__content_type',
    )
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]

    def get_permissions(self):
        if self.action == 'me':
            return [IsAuthenticated()]
        return super().get_permissions()

    @action(detail=False, methods=['get', 'patch'])
    def me(self, request):
        if request.method == 'GET':
            return Response(MeSerializer(request.user).data)

        serializer = MeSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise ValidationError('Você não pode excluir o próprio usuário.')
        instance.delete()


class GroupViewSet(viewsets.ModelViewSet):
    queryset = Group.objects.prefetch_related('permissions__content_type').order_by('name')
    serializer_class = GroupSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]


class PermissionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Permission.objects.select_related('content_type').order_by(
        'content_type__app_label',
        'codename',
    )
    serializer_class = PermissionSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]

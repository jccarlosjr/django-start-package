from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('users', views.UserViewSet, basename='user')
router.register('groups', views.GroupViewSet, basename='group')
router.register('permissions', views.PermissionViewSet, basename='permission')

urlpatterns = [
    path('auth/token/', views.TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', views.TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/token/blacklist/', views.TokenBlacklistView.as_view(), name='token_blacklist'),
    path('', include(router.urls)),
]

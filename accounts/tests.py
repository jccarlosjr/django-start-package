from django.contrib.auth.models import Group, Permission
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from .models import CustomUser

PASSWORD = 'Senha-Forte-123'


class AuthAndRbacTests(APITestCase):
    def setUp(self):
        cache.clear()

    def login(self, email, password=PASSWORD):
        response = self.client.post(
            reverse('token_obtain_pair'),
            {'email': email, 'password': password},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        return response.data

    def auth(self, access):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

    def permission(self, codename, app_label='accounts'):
        return Permission.objects.get(
            codename=codename,
            content_type__app_label=app_label,
        )

    def test_login_refresh_logout_and_profile(self):
        user = CustomUser.objects.create_user(
            email='ana@example.com',
            password=PASSWORD,
            name='Ana',
        )
        tokens = self.login(user.email)
        self.assertEqual(tokens['user']['email'], user.email)

        self.auth(tokens['access'])
        profile = self.client.get(reverse('user-me'))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data['name'], 'Ana')

        refreshed = self.client.post(
            reverse('token_refresh'),
            {'refresh': tokens['refresh']},
            format='json',
        )
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)
        self.assertIn('refresh', refreshed.data)
        self.assertNotEqual(refreshed.data['refresh'], tokens['refresh'])
        self.assertEqual(BlacklistedToken.objects.filter(token__user=user).count(), 1)

        logged_out = self.client.post(
            reverse('token_blacklist'),
            {'refresh': refreshed.data['refresh']},
            format='json',
        )
        self.assertEqual(logged_out.status_code, status.HTTP_200_OK)

        reused = self.client.post(
            reverse('token_refresh'),
            {'refresh': refreshed.data['refresh']},
            format='json',
        )
        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_replayed_refresh_revokes_the_token_family(self):
        user = CustomUser.objects.create_user(
            email='bia@example.com',
            password=PASSWORD,
            name='Bia',
        )
        tokens = self.login(user.email)
        refreshed = self.client.post(
            reverse('token_refresh'),
            {'refresh': tokens['refresh']},
            format='json',
        )
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)

        self.auth(refreshed.data['access'])
        self.assertEqual(self.client.get(reverse('user-me')).status_code, status.HTTP_200_OK)

        replay = self.client.post(
            reverse('token_refresh'),
            {'refresh': tokens['refresh']},
            format='json',
        )
        self.assertEqual(replay.status_code, status.HTTP_401_UNAUTHORIZED)

        user.refresh_from_db()
        self.assertEqual(user.token_version, 1)
        self.assertEqual(
            BlacklistedToken.objects.filter(token__user=user).count(),
            OutstandingToken.objects.filter(user=user).count(),
        )

        self.auth(refreshed.data['access'])
        self.assertEqual(self.client.get(reverse('user-me')).status_code, status.HTTP_401_UNAUTHORIZED)

        rotated_again = self.client.post(
            reverse('token_refresh'),
            {'refresh': refreshed.data['refresh']},
            format='json',
        )
        self.assertEqual(rotated_again.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_password_change_revokes_current_access_token(self):
        user = CustomUser.objects.create_user(
            email='caio@example.com',
            password=PASSWORD,
            name='Caio',
        )
        tokens = self.login(user.email)
        self.auth(tokens['access'])
        updated = self.client.patch(
            reverse('user-me'),
            {'password': 'Outra-Senha-456'},
            format='json',
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)

        rejected = self.client.get(reverse('user-me'))
        self.assertEqual(rejected.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials()
        new_tokens = self.login(user.email, password='Outra-Senha-456')
        self.auth(new_tokens['access'])
        self.assertEqual(self.client.get(reverse('user-me')).status_code, status.HTTP_200_OK)

    def test_group_permissions_gate_user_api(self):
        reader = CustomUser.objects.create_user(
            email='leitor@example.com',
            password=PASSWORD,
            name='Leitor',
        )
        tokens = self.login(reader.email)
        self.auth(tokens['access'])
        denied = self.client.get(reverse('user-list'))
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        group = Group.objects.create(name='Leitor de usuários')
        group.permissions.add(self.permission('view_customuser'))
        reader.groups.add(group)

        tokens = self.login(reader.email)
        self.auth(tokens['access'])
        allowed = self.client.get(reverse('user-list'))
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.assertEqual(allowed.data['count'], 1)

        removed = self.client.delete(reverse('user-detail', args=[reader.pk]))
        self.assertEqual(removed.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_superuser_cannot_grant_permissions_they_do_not_have(self):
        admin = CustomUser.objects.create_superuser(
            email='admin@example.com',
            password=PASSWORD,
            name='Admin',
        )
        manager_group = Group.objects.create(name='Gestor de grupos')
        manager_group.permissions.add(
            self.permission('view_group', app_label='auth'),
            self.permission('add_group', app_label='auth'),
            self.permission('change_group', app_label='auth'),
            self.permission('view_permission', app_label='auth'),
        )
        manager = CustomUser.objects.create_user(
            email='gestor@example.com',
            password=PASSWORD,
            name='Gestor',
        )
        manager.groups.add(manager_group)

        tokens = self.login(manager.email)
        self.auth(tokens['access'])
        created = self.client.post(
            reverse('group-list'),
            {
                'name': 'Perigosa',
                'permission_ids': [self.permission('delete_customuser').id],
            },
            format='json',
        )
        self.assertEqual(created.status_code, status.HTTP_400_BAD_REQUEST)

        safe = self.client.post(
            reverse('group-list'),
            {
                'name': 'Só consulta',
                'permission_ids': [self.permission('view_group', app_label='auth').id],
            },
            format='json',
        )
        self.assertEqual(safe.status_code, status.HTTP_201_CREATED, safe.data)
        self.assertTrue(Group.objects.filter(name='Só consulta').exists())
        self.assertTrue(admin.is_superuser)

    def test_login_is_throttled_after_repeated_attempts(self):
        from accounts.throttles import LoginRateThrottle

        LoginRateThrottle.rate = '2/minute'
        try:
            cache.clear()
            url = reverse('token_obtain_pair')
            payload = {'email': 'ninguem@example.com', 'password': 'senha-errada'}
            for _ in range(2):
                response = self.client.post(url, payload, format='json')
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
            blocked = self.client.post(url, payload, format='json')
            self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        finally:
            del LoginRateThrottle.rate

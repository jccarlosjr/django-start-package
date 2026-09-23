# Django Starter Kit

Kit base para projetos **Django + Django REST Framework**, só com API. Login por JWT, blacklist de refresh token e permissões pelos grupos do Django.

## Stack

- Django
- Django REST Framework
- djangorestframework-simplejwt

## Autenticação

O login usa o e-mail. O access token dura 15 minutos e o refresh token dura 7 dias.

- Cada refresh gira o token e coloca o refresh anterior na blacklist.
- Reutilizar um refresh já invalidado revoga todos os tokens daquele usuário, inclusive access tokens já emitidos.
- Trocar a senha também revoga os tokens em aberto.
- O login aceita no máximo 5 tentativas por minuto por IP. Refresh e logout aceitam 30 por minuto.

Envie o access token no header `Authorization: Bearer <access>`.

### Endpoints

| Método | Caminho | Uso |
| --- | --- | --- |
| POST | `/api/auth/token/` | Login (`email`, `password`) |
| POST | `/api/auth/token/refresh/` | Novo par de tokens (`refresh`) |
| POST | `/api/auth/token/blacklist/` | Logout (`refresh`) |
| GET, PATCH | `/api/users/me/` | Perfil do usuário autenticado |
| GET, POST | `/api/users/` | Lista e cria usuários |
| GET, PUT, PATCH, DELETE | `/api/users/{id}/` | Detalhe do usuário |
| GET, POST | `/api/groups/` | Lista e cria grupos |
| GET, PUT, PATCH, DELETE | `/api/groups/{id}/` | Detalhe do grupo |
| GET | `/api/permissions/` | Permissões que podem ser ligadas a um grupo |

## Permissões

O acesso usa os grupos e as permissões do Django (`auth.Group` e `auth.Permission`). Um usuário pode estar em vários grupos e recebe a união das permissões desses grupos, mais as permissões diretas. Quem confere isso é o `ModelBackend` do Django. Nas views de model, o DRF usa `DjangoModelPermissions`: `POST` exige `add`, `PUT`/`PATCH` exigem `change` e `DELETE` exige `delete`. O `GET` também exige `view`, no mesmo formato que o admin do Django.

Quem não é superusuário só concede permissões que ele mesmo possui. O superusuário ignora essa trava e o admin do Django continua disponível em `/admin/`.

Exemplos de codinomes: `accounts.view_customuser`, `auth.change_group`, `auth.view_permission`.

## Como usar

```bash
python -m venv .venv

# Linux / Mac
source .venv/bin/activate

# Windows
.venv\Scripts\activate

pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

`createsuperuser` pede e-mail, nome e senha.

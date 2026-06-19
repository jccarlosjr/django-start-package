# Django Starter Kit

Um kit base para acelerar o início de novos projetos com **Django + Django REST Framework**, já com autenticação, estrutura de templates e configurações prontas para uso.

---

## Stack

- Django
- Django REST Framework (DRF)
- HTML5 / CSS3 / JavaScript
- Bootstrap (opcional, se utilizado nos templates)

---

## Funcionalidades

### Accounts
- Sistema de autenticação pronto
- Login com opção "lembrar-me"
- Persistência de sessão de usuário
- Estrutura preparada para custom user
- Login através de email

---

### Middleware
- Suporte para controle de acesso simultâneo
- Base pronta para regras de sessão e segurança personalizadas

---

### Sessão de Usuário
- Login com controle de sessão ativa
- Opção de manter usuário logado ("remember me")
- Expiração de sessão configurável
- Persistência entre requisições

---

### Configurações do Projeto
- Idioma padrão: pt-BR
- Timezone configurado para Brasil
- Configuração básica de segurança Django
- Settings organizados para escalabilidade

---

### Static Files
- Estrutura padrão de arquivos estáticos:
  - static/css
  - static/js
  - static/img
- Configurado para uso com collectstatic

---

### Templates
- Base HTML padrão (base.html)
- Estrutura modular com blocos:
  - CSS
  - JS
  - Conteúdo dinâmico
- Layout reutilizável e extensível

---

## Como usar

```bash
# 1. Criar ambiente virtual
python -m venv venv

# 2. Ativar ambiente
# Linux / Mac
source venv/bin/activate

# Windows
venv\Scripts\activate

# 3. Instalar dependências
pip install -r requirements.txt

# 4. Rodar migrações
python manage.py migrate

# 5. Criar superusuário
python manage.py createsuperuser

# 6. Iniciar servidor
python manage.py runserver
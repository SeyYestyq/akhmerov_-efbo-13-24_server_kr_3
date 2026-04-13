# Контрольная работа (FastAPI) - Задания 6-8

Репозиторий содержит решение заданий с 6.1 по 8.2.

## Установка и запуск

1. Создайте и активируйте виртуальное окружение:
   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

2. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```

3. Скопируйте `.env.example` в `.env`:
   ```bash
   cp .env.example .env
   ```

4. Запустите приложение:
   ```bash
   uvicorn app.main:app --reload
   ```
   > При первом запуске автоматически инициализируется база данных SQLite (`sqlite.db`) и создаются таблицы `users` и `todos`. (Также в БД будут созданы пользователи `admin:adminpass` и `guest:guestpass` для проверки ролей).

## Документация (Задание 6.3)

Приложение поддерживает два режима, определяемых переменной `MODE` в `.env`: `DEV` и `PROD`.

В режиме `DEV` доступ к `/docs` защищен **базовой аутентификацией**:
- Логин: `valid_user`
- Пароль: `valid_password`

```bash
curl -u valid_user:valid_password http://localhost:8000/docs
```

В режиме `PROD` возвращается страница 404 (документация отключена).

## Тестирование API

### 1. Регистрация и Логин (JWT) - Задания 6.4, 6.5, 8.1
**Регистрация нового пользователя:**
```bash
curl -X POST -H "Content-Type: application/json" -d '{"username":"user1","password":"correctpass"}' http://localhost:8000/register
```

**Успешный логин:**
```bash
curl -X POST -H "Content-Type: application/json" -d '{"username":"user1","password":"correctpass"}' http://localhost:8000/login
```
*(Скопируйте полученный `access_token`)*

### 2. Защищённые эндпоинты (Роли) - Задание 7.1
Доступ возможен только с JWT токеном в заголовках.
```bash
TOKEN="ваш_токен_здесь"
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/protected_resource
```

### 3. CRUD-операции Todo (Задание 8.2)

**Создать Todo:**
```bash
curl -X POST -H "Content-Type: application/json" -d '{"title":"Buy groceries","description":"Milk, eggs, bread"}' http://localhost:8000/todos
```

**Получить Todo:**
```bash
curl http://localhost:8000/todos/1
```

**Обновить Todo:**
```bash
curl -X PUT -H "Content-Type: application/json" -d '{"title":"Buy groceries","description":"Milk, eggs, bread","completed":true}' http://localhost:8000/todos/1
```

**Удалить Todo:**
```bash
curl -X DELETE http://localhost:8000/todos/1
```

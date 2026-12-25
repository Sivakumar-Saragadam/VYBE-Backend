# VYBE Backend

Backend API for VYBE, a location-based community and discovery application.

## Tech Stack

- Python
- FastAPI
- PostgreSQL
- SQLAlchemy
- Alembic
- JWT Authentication
- Argon2 Password Hashing
- Brevo Transactional Email

## Features

- User registration
- Email verification
- JWT authentication
- Access and refresh tokens
- Token refresh
- Logout and refresh-token revocation
- Resend verification code and password reset
- User profiles, profile photos and account deletion
- Events, nearby and map search, favourites and event images
- Event reports and user blocking

## Project Structure

```text
app/
├── api/
│   └── v1/
├── core/
├── db/
├── models/
├── schemas/
└── services/

alembic/
```

## Deploying

Run the migrations before starting a new version:

```bash
alembic upgrade head
```

The database needs the PostGIS extension. The first migration that uses it
creates it, if the database user is allowed to.

## Tests

The tests wipe the database they run against, so they only accept a separate
one with `test` in its name:

```bash
pip install -r requirements-dev.txt
createdb vybe_test
TEST_DATABASE_URL=postgresql+psycopg://localhost/vybe_test pytest
```

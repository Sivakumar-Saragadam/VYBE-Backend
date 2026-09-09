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
- User profiles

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
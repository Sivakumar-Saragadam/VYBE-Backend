import os

from dotenv import load_dotenv

load_dotenv()


VERIFICATION_CODE_EXPIRE_MINUTES = 10
VERIFICATION_CODE_MAX_ATTEMPTS = 5

BREVO_API_KEY = os.getenv("BREVO_API_KEY")
BREVO_SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL")
BREVO_SENDER_NAME = os.getenv("BREVO_SENDER_NAME", "VYBE")

# Reports sent from the app arrive here.
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "sk.saragadam@gmail.com")


SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
SUPABASE_EVENT_IMAGES_BUCKET = os.getenv(
    "SUPABASE_EVENT_IMAGES_BUCKET",
    "event-images",
)



JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)

REFRESH_TOKEN_EXPIRE_DAYS = int(
    os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "30")
)
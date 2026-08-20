import jwt
from supabase import create_client, Client
from app.core.config import settings

# Verifies user access tokens issued by Supabase Auth via the project's JWKS endpoint
_jwks_client = jwt.PyJWKClient(f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json")

# Server-side client authenticated with the secret key — bypasses Row Level Security.
# Only used in backend code, never exposed to the app.
supabase: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SECRET_KEY)


def verify_supabase_token(token: str):
    try:
        signing_key = _jwks_client.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
        )
    except Exception:
        return None

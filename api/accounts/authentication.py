import logging
from functools import cache

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework import authentication, exceptions

logger = logging.getLogger(__name__)


def issuer():
    return f"https://cognito-idp.{settings.COGNITO_REGION}.amazonaws.com/{settings.COGNITO_USER_POOL_ID}"


@cache
def jwks_client():
    return jwt.PyJWKClient(
        f"{issuer()}/.well-known/jwks.json", cache_keys=True, lifespan=3600, timeout=5
    )


class AuthUnavailable(exceptions.APIException):
    """We couldn't verify the token (our or Cognito's problem), not a bad token."""

    status_code = 503
    default_detail = "Authentication service unavailable. Try again later."
    default_code = "auth_unavailable"


class CognitoAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        parts = authentication.get_authorization_header(request).split()
        if not parts or parts[0].lower() != b"bearer":
            return None
        if len(parts) != 2:
            raise exceptions.AuthenticationFailed("Invalid Authorization header.")

        claims = self._verify(parts[1].decode())
        return self._get_or_create_user(claims), claims

    def authenticate_header(self, request):
        return 'Bearer realm="api"'

    def _verify(self, token):
        try:
            key = jwks_client().get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=issuer(),
                options={
                    "require": ["exp", "iat", "iss", "sub", "token_use", "client_id"]
                },
            )
        # Order matters: PyJWKClientConnectionError subclasses PyJWTError.
        except jwt.PyJWKClientConnectionError as e:
            logger.warning("JWKS fetch failed: %s", e)
            raise AuthUnavailable() from e
        except jwt.PyJWTError as e:
            logger.info("Rejected token: %s", e)
            raise exceptions.AuthenticationFailed("Invalid or expired token.")

        if claims["token_use"] != "access":
            raise exceptions.AuthenticationFailed("Access token required.")
        if claims["client_id"] not in settings.COGNITO_APP_CLIENT_IDS:
            raise exceptions.AuthenticationFailed("Token not issued for this API.")
        return claims

    def _get_or_create_user(self, claims):
        User = get_user_model()
        sub = claims["sub"]
        user = User.objects.filter(cognito_sub=sub).first()
        if user is None:
            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        username=claims["username"], cognito_sub=sub
                    )
            except IntegrityError:
                user = User.objects.get(cognito_sub=sub)
        if not user.is_active:
            raise exceptions.AuthenticationFailed("User is inactive.")
        return user

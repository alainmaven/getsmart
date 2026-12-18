import time
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

REGION = "us-east-1"
POOL_ID = "us-east-1_TestPool"
CLIENT_ID = "test-client"
ISSUER = f"https://cognito-idp.{REGION}.amazonaws.com/{POOL_ID}"

# Our stand-in for Cognito's signing key, plus an attacker's key.
SIGNING_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ATTACKER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def make_token(key=SIGNING_KEY, drop=(), **overrides):
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "sub": "sub-123",
        "username": "sub-123",
        "token_use": "access",
        "client_id": CLIENT_ID,
        "iat": now,
        "exp": now + 3600,
        **overrides,
    }
    for name in drop:
        claims.pop(name)
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-kid"})


@override_settings(
    COGNITO_REGION=REGION,
    COGNITO_USER_POOL_ID=POOL_ID,
    COGNITO_APP_CLIENT_IDS=[CLIENT_ID],
)
class CognitoAuthenticationTests(APITestCase):
    url = "/api/me/"

    def setUp(self):
        patcher = patch("accounts.authentication.jwks_client")
        self.jwks = patcher.start()
        self.addCleanup(patcher.stop)
        signing_key = self.jwks.return_value.get_signing_key_from_jwt.return_value
        signing_key.key = SIGNING_KEY.public_key()

    def get(self, token):
        return self.client.get(self.url, HTTP_AUTHORIZATION=f"Bearer {token}")

    # --- happy path -------------------------------------------------------

    def test_valid_token_creates_user_once(self):
        first = self.get(make_token())
        second = self.get(make_token())

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["id"], second.json()["id"])
        user = get_user_model().objects.get(cognito_sub="sub-123")
        self.assertEqual(user.username, "sub-123")

    def test_existing_user_is_matched_by_sub(self):
        user = get_user_model().objects.create_user(
            username="someone", cognito_sub="sub-123"
        )
        response = self.get(make_token())
        self.assertEqual(response.json()["id"], user.id)

    # --- rejected tokens --------------------------------------------------

    def test_rejected_tokens(self):
        now = int(time.time())
        cases = {
            "expired": (make_token(exp=now - 10), "Invalid or expired token."),
            "wrong issuer": (
                make_token(iss="https://evil.example.com"),
                "Invalid or expired token.",
            ),
            "forged signature": (
                make_token(key=ATTACKER_KEY),
                "Invalid or expired token.",
            ),
            "missing claim": (
                make_token(drop=["client_id"]),
                "Invalid or expired token.",
            ),
            "id token": (make_token(token_use="id"), "Access token required."),
            "other app client": (
                make_token(client_id="other-client"),
                "Token not issued for this API.",
            ),
            "not a jwt": ("not-a-jwt", "Invalid or expired token."),
        }
        for name, (token, detail) in cases.items():
            with self.subTest(name):
                response = self.get(token)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["detail"], detail)
                self.assertEqual(response["WWW-Authenticate"], 'Bearer realm="api"')

        # A rejected token must never provision a user.
        self.assertFalse(get_user_model().objects.exists())

    def test_inactive_user_is_rejected(self):
        get_user_model().objects.create_user(
            username="sub-123", cognito_sub="sub-123", is_active=False
        )
        response = self.get(make_token())
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "User is inactive.")

    # --- header handling --------------------------------------------------

    def test_missing_header(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response["WWW-Authenticate"], 'Bearer realm="api"')
        self.jwks.assert_not_called()

    def test_malformed_header(self):
        response = self.client.get(self.url, HTTP_AUTHORIZATION="Bearer a b")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Invalid Authorization header.")

    # --- dependency failure -----------------------------------------------

    def test_jwks_unreachable_is_503_not_401(self):
        self.jwks.return_value.get_signing_key_from_jwt.side_effect = (
            jwt.PyJWKClientConnectionError("connection refused")
        )
        response = self.get(make_token())
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("WWW-Authenticate", response)

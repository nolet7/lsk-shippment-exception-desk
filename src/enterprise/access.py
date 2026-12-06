"""Validate the signed IAP identity before any enterprise request reaches the desk."""
import os
from contextvars import ContextVar
from functools import lru_cache

principal = ContextVar("enterprise_principal", default=None)


def enabled():
    return os.getenv("LSK_ENTERPRISE") == "1"


@lru_cache(maxsize=1)
def cert_request():
    import cachecontrol
    import requests
    from google.auth.transport.requests import Request

    return Request(session=cachecontrol.CacheControl(requests.Session()))


def verify(assertion):
    import google.auth.exceptions
    from google.oauth2 import id_token

    audience = os.getenv("LSK_IAP_AUDIENCE")
    if not audience or not assertion or len(assertion) > 8192:
        return None
    try:
        claims = id_token.verify_token(assertion, cert_request(), audience=audience,
                                       certs_url="https://www.gstatic.com/iap/verify/public_key")
    except (ValueError, google.auth.exceptions.GoogleAuthError):
        return None
    subject = claims.get("sub")
    if claims.get("iss") != "https://cloud.google.com/iap" or not isinstance(subject, str) or not subject:
        return None
    return subject

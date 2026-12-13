"""Small server-side client for Paystack's hosted test checkout."""
import json
from urllib.error import URLError
from http.client import HTTPException
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings


class GatewayUnavailable(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_data(path, payload=None):
    if not settings.PAYSTACK_SECRET_KEY:
        raise GatewayUnavailable
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(
        "https://api.paystack.co/transaction/" + path, data=body,
        headers={"Authorization": "Bearer " + settings.PAYSTACK_SECRET_KEY,
                 "Content-Type": "application/json"},
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            result = json.load(response)
    except (URLError, OSError, ValueError, HTTPException) as error:
        raise GatewayUnavailable from error
    if not isinstance(result, dict) or result.get("status") is not True or not isinstance(result.get("data"), dict):
        raise GatewayUnavailable
    return result["data"]


def initialize(attempt, callback):
    data = request_data("initialize", {
        "reference": str(attempt.reference), "amount": attempt.amount_kobo,
        "currency": attempt.currency, "email": attempt.email, "callback_url": callback,
    })
    url = data.get("authorization_url")
    if not isinstance(url, str) or data.get("reference") != str(attempt.reference):
        raise GatewayUnavailable
    if urlsplit(url)[:2] != ("https", "checkout.paystack.com") or len(url) > 200:
        raise GatewayUnavailable
    return url


def verify(attempt):
    return request_data("verify/" + str(attempt.reference))

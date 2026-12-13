import hashlib
import json
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import AccessToken

from .models import RefreshSession


COOKIE = "wisdom_refresh"
COOKIE_PATH = "/api/auth/"
LIFETIME = timedelta(days=7)


@require_GET
@never_cache
def csrf(request):
    return JsonResponse({"csrf": get_token(request)})


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def token_response(request, user, secret, lifetime):
    response = JsonResponse({"access": str(AccessToken.for_user(user)), "csrf": get_token(request)})
    response.set_cookie(COOKIE, secret, max_age=int(lifetime.total_seconds()), path=COOKIE_PATH,
                        httponly=True, secure=settings.SESSION_COOKIE_SECURE, samesite="Lax")
    return response


def credentials(request):
    if request.content_type != "application/json":
        return request.POST
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) and all(isinstance(v, str) for v in data.values()) else {}


def establish(request, user):
    previous = request.session.get("refresh_id")
    if previous:
        RefreshSession.objects.filter(pk=previous).delete()
    login(request, user)
    request.session.set_expiry(int(LIFETIME.total_seconds()))
    secret = secrets.token_urlsafe(48)
    row = RefreshSession.objects.create(user=user, digest=digest(secret), expires_at=timezone.now() + LIFETIME)
    request.session["refresh_id"] = row.pk
    return token_response(request, user, secret, LIFETIME)


@require_POST
@never_cache
@transaction.atomic
def register(request):
    form = UserCreationForm(credentials(request))
    if form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            form.add_error("username", "That username is already in use.")
        else:
            return establish(request, user)
    return JsonResponse({"errors": dict(form.errors)}, status=400)


@require_POST
@never_cache
@transaction.atomic
def sign_in(request):
    form = AuthenticationForm(request, data=credentials(request))
    if form.is_valid():
        return establish(request, form.get_user())
    return JsonResponse({"errors": dict(form.errors)}, status=400)


@require_POST
@never_cache
def refresh(request):
    secret = request.COOKIES.get(COOKIE, "")
    if secret and request.user.is_authenticated:
        now = timezone.now()
        rows = RefreshSession.objects.filter(pk=request.session.get("refresh_id"), user=request.user,
                                             digest=digest(secret), expires_at__gt=now)
        expiry = rows.values_list("expires_at", flat=True).first()
        replacement = secrets.token_urlsafe(48)
        # Only one request may exchange a given refresh credential.
        if expiry and rows.update(digest=digest(replacement)):
            return token_response(request, request.user, replacement, expiry - now)
    return JsonResponse({"detail": "Sign in again."}, status=401)


@require_POST
@never_cache
def sign_out(request):
    RefreshSession.objects.filter(pk=request.session.get("refresh_id")).delete()
    logout(request)
    response = JsonResponse({"csrf": get_token(request)})
    response.delete_cookie(COOKIE, path=COOKIE_PATH, samesite="Lax")
    return response


class StorefrontBearerMiddleware:
    """Authenticate storefront API reads and writes. Native navigation uses Django sessions."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.authentication = JWTAuthentication()

    def __call__(self, request):
        if request.path.startswith(("/admin/", "/api/auth/", "/payments/webhook/")):
            return self.get_response(request)
        if request.headers.get("Authorization"):
            try:
                identity = self.authentication.authenticate(request)
                if not identity:
                    raise AuthenticationFailed()
                user, _ = identity
                if request.user.is_authenticated and request.user.pk != user.pk:
                    raise AuthenticationFailed()
                request.user = user
            except AuthenticationFailed:
                return JsonResponse({"detail": "Invalid access token."}, status=401)
        elif request.headers.get("Accept") == "application/json" and request.session.get("refresh_id"):
            return JsonResponse({"detail": "Access token required."}, status=401)
        return self.get_response(request)

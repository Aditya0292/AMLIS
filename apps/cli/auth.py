"""Supabase REST authentication (Email, Phone OTP, Google OAuth) with local offline fallback."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HttpPost = Callable[[str, dict[str, str], dict[str, object]], dict[str, object]]


@dataclass(frozen=True)
class AuthSession:
    user_id: str
    display_name: str
    provider: str
    contact: str


def sanitize_user_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", raw.strip()).strip("_")[:32]
    if not cleaned:
        raise ValueError("User identifier cannot be empty")
    return cleaned


def _read_env_optional(env_path: Path, key: str) -> str | None:
    if not env_path.is_file():
        return None
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == key:
            cleaned = value.strip().strip("\"'")
            return cleaned or None
    return None


def load_supabase_config(env_path: Path = Path(".env")) -> tuple[str, str] | None:
    url = _read_env_optional(env_path, "SUPABASE_URL")
    key = _read_env_optional(env_path, "SUPABASE_ANON_KEY") or _read_env_optional(
        env_path, "SUPABASE_PUBLISHABLE_KEY"
    )
    if url and key:
        return url.rstrip("/"), key
    return None


def _default_post(url: str, headers: dict[str, str], body: dict[str, object]) -> dict[str, object]:
    request = Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urlopen(request, timeout=20) as response:  # noqa: S310
            payload = json.loads(response.read(131_072))
    except HTTPError as exc:
        detail = exc.read(1024).decode("utf-8", errors="replace")
        raise ValueError(f"Supabase auth failed (HTTP {exc.code}): {detail}") from None
    except (URLError, TimeoutError) as exc:
        raise OSError(f"Supabase auth unreachable: {exc}") from None
    if not isinstance(payload, dict):
        raise ValueError("Unexpected Supabase auth response")
    return payload


class SupabaseAuthClient:
    """Zero-dependency REST client for Supabase GoTrue auth endpoints."""

    def __init__(self, url: str, anon_key: str, *, post: HttpPost = _default_post) -> None:
        self.url = url.rstrip("/")
        self.anon_key = anon_key
        self._post = post

    def _headers(self) -> dict[str, str]:
        return {
            "apikey": self.anon_key,
            "Authorization": f"Bearer {self.anon_key}",
            "Content-Type": "application/json",
        }

    def signup_email(self, email: str, password: str) -> AuthSession:
        res = self._post(
            f"{self.url}/auth/v1/signup", self._headers(), {"email": email, "password": password}
        )
        user = res.get("user") if isinstance(res.get("user"), dict) else res
        uid = str(user.get("id") or email) if isinstance(user, dict) else email
        return AuthSession(sanitize_user_id(uid), email, "supabase_email", email)

    def login_email(self, email: str, password: str) -> AuthSession:
        res = self._post(
            f"{self.url}/auth/v1/token?grant_type=password",
            self._headers(),
            {"email": email, "password": password},
        )
        user = res.get("user")
        uid = str(user.get("id")) if isinstance(user, dict) and user.get("id") else email
        return AuthSession(sanitize_user_id(uid), email, "supabase_email", email)

    def send_phone_otp(self, phone: str) -> None:
        self._post(f"{self.url}/auth/v1/otp", self._headers(), {"phone": phone})

    def verify_phone_otp(self, phone: str, token: str) -> AuthSession:
        res = self._post(
            f"{self.url}/auth/v1/verify",
            self._headers(),
            {"phone": phone, "token": token, "type": "sms"},
        )
        user = res.get("user")
        uid = str(user.get("id")) if isinstance(user, dict) and user.get("id") else phone
        return AuthSession(sanitize_user_id(uid), phone, "supabase_phone", phone)

    def google_oauth_url(self, redirect_to: str = "http://localhost:54321/callback") -> str:
        query = urlencode({"provider": "google", "redirect_to": redirect_to})
        return f"{self.url}/auth/v1/authorize?{query}"

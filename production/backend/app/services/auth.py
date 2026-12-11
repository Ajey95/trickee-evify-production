import logging
import asyncio
import json
import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AccessRequest, RefreshSession, User
from app.services.account_policy import has_capability
from app.services.serving_access import bind_actor, bind_bootstrap, request_intent

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
logger = logging.getLogger(__name__)
_JWKS_CACHE_TTL_SECONDS = 3600
_JWKS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_SUPABASE_ASYMMETRIC_ALGORITHMS = {"ES256", "RS256"}

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, password_hash: str) -> bool:
    return pwd_context.verify(plain_password, password_hash)


def create_access_token(payload: dict[str, Any], expire_minutes: int | None = None) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=expire_minutes or settings.access_token_expire_minutes)
    to_encode = payload.copy()
    to_encode.update({"exp": expire, "typ": to_encode.get("typ", "access")})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def _credentials_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _workspace_access_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Workspace access is pending approval",
    )


def decode_local_token(token: str, settings, *, purpose: str | None) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm],
            options={"require": ["exp", "sub"]},
        )
        return payload if payload["sub"] and payload.get("purpose") == purpose else None
    except (jwt.PyJWTError, TypeError, ValueError, OverflowError):
        # NumericDate claims with invalid JSON types must also fail closed.
        return None


def _decode_trickee_token(token: str, settings) -> dict[str, Any] | None:
    return decode_local_token(token, settings, purpose=None)


def _provider_allowed(payload: dict[str, Any], settings) -> bool:
    if payload.get("auth_provider") == "demo":
        from app.services.finance_demo import enabled
        return enabled(settings)
    required = (settings.auth_required_provider or "legacy").lower()
    if required in {"", "legacy", "any"}:
        return settings.legacy_auth_enabled or payload.get("auth_provider") in {"google", "firebase", "supabase"}
    return payload.get("auth_provider") == required


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def refresh_token_hash(refresh_token: str) -> str:
    return hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()


def _request_user_agent(request) -> str | None:
    user_agent = request.headers.get("user-agent") if request else None
    return user_agent[:255] if user_agent else None


def _request_ip(request) -> str | None:
    if not request:
        return None
    return (request.client.host[:80] if request.client else None)


def create_refresh_session(
    db: Session,
    user: User,
    request=None,
    *,
    auth_provider: str = "google",
) -> str:
    settings = get_settings()
    raw_token = generate_refresh_token()
    now = datetime.utcnow()
    session = RefreshSession(
        user_id=user.id,
        token_hash=refresh_token_hash(raw_token),
        auth_provider=auth_provider,
        user_agent=_request_user_agent(request),
        ip_address=_request_ip(request),
        created_at=now,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session)
    db.commit()
    return raw_token


def rotate_refresh_session(db: Session, refresh_token: str, request=None) -> tuple[User, str]:
    bind_bootstrap(db, "refresh", refresh_token_hash(refresh_token))
    now = datetime.utcnow()
    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.token_hash == refresh_token_hash(refresh_token))
        .first()
    )
    if (
        not session
        or session.revoked_at is not None
        or session.rotated_at is not None
        or session.expires_at <= now
    ):
        raise _credentials_error()

    user = db.get(User, session.user_id)
    if not user or not user.is_active or user.deleted_at is not None:
        raise _credentials_error()

    new_raw_token = generate_refresh_token()
    new_session = RefreshSession(
        user_id=user.id,
        token_hash=refresh_token_hash(new_raw_token),
        auth_provider=session.auth_provider,
        user_agent=_request_user_agent(request),
        ip_address=_request_ip(request),
        created_at=now,
        expires_at=now + timedelta(days=get_settings().refresh_token_expire_days),
    )
    db.add(new_session)
    db.flush()
    session.rotated_at = now
    session.replaced_by_session_id = new_session.id
    db.commit()
    db.refresh(user)
    return user, new_raw_token


def revoke_refresh_session(db: Session, refresh_token: str) -> bool:
    bind_bootstrap(db, "refresh", refresh_token_hash(refresh_token))
    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.token_hash == refresh_token_hash(refresh_token))
        .first()
    )
    if not session or session.revoked_at is not None:
        return False
    session.revoked_at = datetime.utcnow()
    db.commit()
    return True


def _normalized_supabase_url(settings) -> str | None:
    if not settings.supabase_url:
        return None
    return settings.supabase_url.rstrip("/")


def _supabase_issuer(settings) -> str | None:
    supabase_url = _normalized_supabase_url(settings)
    if not supabase_url:
        return None
    return f"{supabase_url}/auth/v1"


def _supabase_jwks_url(settings) -> str | None:
    if settings.supabase_jwks_url:
        return settings.supabase_jwks_url
    issuer = _supabase_issuer(settings)
    if not issuer:
        return None
    return f"{issuer}/.well-known/jwks.json"


def _keys_unprepared():
    return HTTPException(503, "Identity verification is preparing. Retry shortly.", headers={"Retry-After": "10"})


def _fetch_supabase_jwks(jwks_url: str, *, force_refresh: bool = False) -> dict[str, Any]:
    """Cache-only bearer path. Rotation is prepared by the lifespan refresher."""
    now = time.time()
    cached = _JWKS_CACHE.get(jwks_url)
    if cached and cached[0] > now:
        return cached[1]
    raise _keys_unprepared()


def refresh_supabase_jwks(jwks_url: str) -> None:
    """Only startup/background jobs call this bounded remote operation."""
    if not jwks_url.startswith("https://"):
        raise ValueError("HTTPS identity endpoint required")
    deadline = time.monotonic() + 2.0
    with httpx.Client(timeout=2.0, follow_redirects=False, trust_env=False) as client:
        with client.stream("GET", jwks_url) as resp:
            resp.raise_for_status()
            chunks, total = [], 0
            for chunk in resp.iter_bytes():
                total += len(chunk)
                if total > 128 * 1024:
                    raise ValueError("Identity key response is too large")
                if time.monotonic() > deadline:
                    raise ValueError("Identity preparation deadline exceeded")
                chunks.append(chunk)
            jwks = json.loads(b"".join(chunks))
    if not isinstance(jwks, dict) or not isinstance(jwks.get("keys"), list) or not 1 <= len(jwks["keys"]) <= 32:
        raise ValueError("Invalid identity key set")
    _JWKS_CACHE[jwks_url] = (time.time() + _JWKS_CACHE_TTL_SECONDS, jwks)


def start_identity_refresh(app, settings):
    """Shared main/CBC bridge lifecycle; provider I/O never runs in a handler."""
    url = _supabase_jwks_url(settings)
    previous = getattr(app.state, "identity_refresh", None)
    if not url or (previous is not None and not previous.done()):
        return
    async def refresh():
        while True:
            try:
                await asyncio.to_thread(refresh_supabase_jwks, url)
            except Exception:
                logger.warning("Identity key preparation unavailable")
            await asyncio.sleep(10)
    app.state.identity_refresh = asyncio.create_task(refresh())


async def stop_identity_refresh(app):
    task = getattr(app.state, "identity_refresh", None)
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


def _select_jwks_key(jwks: dict[str, Any], kid: str | None) -> dict[str, Any] | None:
    keys = jwks.get("keys") or []
    if kid:
        return next((key for key in keys if key.get("kid") == kid), None)
    return keys[0] if len(keys) == 1 else None


def _decode_supabase_token(token: str, settings) -> dict[str, Any] | None:
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg")

        if alg == "HS256" and settings.supabase_jwt_secret:
            issuer = _supabase_issuer(settings)
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=settings.supabase_jwt_audience,
                issuer=issuer,
                options={"require": ["exp", "sub", "aud"]},
            )

        if alg not in _SUPABASE_ASYMMETRIC_ALGORITHMS:
            return None

        issuer = _supabase_issuer(settings)
        jwks_url = _supabase_jwks_url(settings)
        if not issuer or not jwks_url:
            return None

        kid = header.get("kid")
        jwks = _fetch_supabase_jwks(jwks_url)
        key = _select_jwks_key(jwks, kid)
        if key is None:
            raise _keys_unprepared()

        verification_key = jwt.PyJWK.from_dict(key)
        key_ops = key.get("key_ops", ["verify"])
        if (
            verification_key.algorithm_name != alg
            or key.get("use", "sig") != "sig"
            or not isinstance(key_ops, list)
            or "verify" not in key_ops
        ):
            return None

        return jwt.decode(
            token,
            verification_key,
            algorithms=[alg],
            audience=settings.supabase_jwt_audience,
            issuer=issuer,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Supabase JWT validation failed: %s", exc.__class__.__name__)
        return None


def _find_supabase_user(db: Session, payload: dict[str, Any]) -> User | None:
    supabase_user_id = payload.get("sub")
    email = payload.get("email")
    user = None
    if supabase_user_id:
        user = db.query(User).filter(User.supabase_user_id == str(supabase_user_id)).first()
    if not user and email:
        user = db.query(User).filter(User.email == email).first()
        if user:
            user.supabase_user_id = str(supabase_user_id) if supabase_user_id else None
            user.auth_provider = "supabase"
            db.commit()
            db.refresh(user)
    return user


def record_supabase_access_request(db: Session, payload: dict[str, Any]) -> AccessRequest | None:
    email = payload.get("email")
    if not email:
        return None
    metadata = payload.get("user_metadata") or {}
    requested_role = metadata.get("requested_role") or metadata.get("role") or "driver"
    if requested_role not in {"fleet_operator", "driver", "trickee_admin", "finance_partner"}:
        requested_role = "fleet_operator"
    requested_vehicle_id = metadata.get("requested_vehicle_id") or metadata.get("vehicle_id")
    full_name = metadata.get("full_name") or metadata.get("name") or email.split("@")[0]
    company = metadata.get("company") or metadata.get("fleet") or metadata.get("organization")
    row = db.query(AccessRequest).filter(AccessRequest.email == email).first()
    if not row:
        row = AccessRequest(
            email=email,
            full_name=full_name,
            company=company,
            requested_role=requested_role,
            requested_vehicle_id=requested_vehicle_id,
        )
        db.add(row)
    row.supabase_user_id = str(payload.get("sub")) if payload.get("sub") else row.supabase_user_id
    row.full_name = full_name or row.full_name
    row.company = company or row.company
    if row.status == "pending":
        row.requested_role = requested_role
        row.requested_vehicle_id = requested_vehicle_id or row.requested_vehicle_id
    db.commit()
    return row


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
    request: Request = None,
) -> User:
    settings = get_settings()
    credentials_error = _credentials_error()

    trickee_payload = _decode_trickee_token(token, settings)
    actor_id = None
    if trickee_payload:
        if not _provider_allowed(trickee_payload, settings):
            raise credentials_error
        actor_id = str(trickee_payload["sub"])

    if actor_id is None and (settings.auth_required_provider or "").lower() != "google":
        supabase_payload = _decode_supabase_token(token, settings)
        if supabase_payload:
            bind_bootstrap(db, "email", str(supabase_payload.get("email") or ""), provider="supabase", subject=str(supabase_payload["sub"]))
            user = _find_supabase_user(db, supabase_payload)
            if not user or not user.is_active or user.deleted_at is not None:
                if not user:
                    record_supabase_access_request(db, supabase_payload)
                raise _workspace_access_error()
            actor_id = user.id

    if not actor_id or len(actor_id) > 128:
        raise credentials_error

    # Local subjects are already signature-verified. Read current permissions
    # directly under actor RLS; external subjects still need bootstrap mapping.
    bind_actor(db, actor_id, request_intent(request), bootstrap_transition=True,
               partner=str(request.query_params.get("partner_id", "")) if request else "",
               asset=str(request.path_params.get("asset_id", request.query_params.get("asset_id", ""))) if request else "")
    current_user = db.get(User, actor_id, populate_existing=True)
    if not current_user or not current_user.is_active or current_user.deleted_at is not None:
        raise credentials_error

    demo_session = bool(trickee_payload and trickee_payload.get("auth_provider") == "demo")
    if demo_session:
        from app.services.finance_demo import is_demo_user
        from app.services.driver_demo import is_driver_demo
        if not is_demo_user(current_user) and not is_driver_demo(current_user):
            raise credentials_error
        if is_driver_demo(current_user) and request is not None:
            path = request.url.path.removeprefix(settings.api_prefix)
            permitted = path.startswith(('/mobile/finance/', '/mobile/programmes/')) or path in {'/mobile/me', '/mobile/alerts', '/auth/me', '/auth/logout'}
            if not permitted: raise HTTPException(403, 'Driver demonstration cannot operate a live vehicle')

    if current_user.role == 'finance_partner':
        google_session = bool(trickee_payload and trickee_payload.get('auth_provider') == 'google')
        if not google_session and 'supabase_payload' in locals() and supabase_payload:
            google_session = (supabase_payload.get('app_metadata') or {}).get('provider') == 'google' and any(m.get('method') == 'oauth' for m in supabase_payload.get('amr',[]))
        if not google_session and not demo_session:
            raise HTTPException(403,'Finance access requires Google sign-in')
        if request is not None:
            path=request.url.path
            allowed=path.startswith(settings.api_prefix+'/finance/') or path in {settings.api_prefix+'/auth/me',settings.api_prefix+'/auth/logout',settings.api_prefix+'/auth/refresh'}
            if not allowed:raise HTTPException(403,'Finance users can access only their finance workspace')

    if request is not None and getattr(current_user, "access_mode", "full") == "read_only":
        method = request.method.upper()
        mock_sos_path = f"{settings.api_prefix}/admin/mock-sos"
        mock_sos_allowed = request.url.path == mock_sos_path and has_capability(current_user, "mock_sos")
        if method not in {"GET", "HEAD", "OPTIONS"} and not mock_sos_allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account has view-only access",
            )

    return current_user


def require_roles(*roles: str):
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return current_user

    return dependency

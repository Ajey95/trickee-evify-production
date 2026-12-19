import logging
import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.services.workspace_sessions import active_session, close_session, start_session
from app.models import AccessRequest, RefreshSession, User
from app.services.account_policy import has_capability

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


def _decode_trickee_token(token: str, settings) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        return payload if payload.get("sub") else None
    except JWTError:
        return None


def _provider_allowed(payload: dict[str, Any], settings) -> bool:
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
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()[:80]
    return (request.client.host[:80] if request.client else None)


def create_refresh_session(
    db: Session,
    user: User,
    request=None,
    *,
    auth_provider: str = "google",
    workspace_id: str | None = None,
) -> str:
    settings = get_settings()
    raw_token = generate_refresh_token()
    now = datetime.utcnow()
    session = RefreshSession(
        workspace_id=workspace_id,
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


def rotate_refresh_session(db: Session, refresh_token: str, request=None, response=None) -> tuple[User, str]:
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

    workspace = None
    if session.workspace_id:
        workspace = active_session(db, session.workspace_id, user.id, lock=True)
        if not workspace:
            raise _credentials_error()
        db.refresh(session)
        if session.rotated_at or session.revoked_at:
            raise _credentials_error()
    elif request is not None and response is not None:
        db.refresh(session, with_for_update=True)
        if session.rotated_at or session.revoked_at:
            raise _credentials_error()
        session.workspace_id = start_session(
            db, user, request, response, timedelta(days=get_settings().refresh_token_expire_days), migrating=True
        )
    if request is not None:
        request.state.workspace_id = session.workspace_id
    new_raw_token = generate_refresh_token()
    new_session = RefreshSession(
        workspace_id=session.workspace_id,
        user_id=user.id,
        token_hash=refresh_token_hash(new_raw_token),
        auth_provider=session.auth_provider,
        user_agent=_request_user_agent(request),
        ip_address=_request_ip(request),
        created_at=now,
        expires_at=now + timedelta(days=get_settings().refresh_token_expire_days),
    )
    if workspace:
        workspace.expires_at = new_session.expires_at
    db.add(new_session)
    db.flush()
    session.rotated_at = now
    session.replaced_by_session_id = new_session.id
    db.commit()
    db.refresh(user)
    return user, new_raw_token


def revoke_refresh_session(db: Session, refresh_token: str) -> bool:
    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.token_hash == refresh_token_hash(refresh_token))
        .first()
    )
    if not session or session.revoked_at is not None:
        return False
    if session.workspace_id:
        workspace = active_session(db, session.workspace_id, session.user_id, lock=True)
        db.refresh(session)
        if not workspace or session.rotated_at or session.revoked_at:
            return False
        close_session(db, workspace, datetime.utcnow(), "logout")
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


def _fetch_supabase_jwks(jwks_url: str, *, force_refresh: bool = False) -> dict[str, Any]:
    now = time.time()
    cached = _JWKS_CACHE.get(jwks_url)
    if cached and not force_refresh and cached[0] > now:
        return cached[1]

    with httpx.Client(timeout=4.0) as client:
        resp = client.get(jwks_url)
        resp.raise_for_status()
        jwks = resp.json()

    _JWKS_CACHE[jwks_url] = (now + _JWKS_CACHE_TTL_SECONDS, jwks)
    return jwks


def _select_jwks_key(jwks: dict[str, Any], kid: str | None) -> dict[str, Any] | None:
    keys = jwks.get("keys") or []
    if kid:
        return next((key for key in keys if key.get("kid") == kid), None)
    return keys[0] if len(keys) == 1 else None


def _decode_supabase_token(token: str, settings) -> dict[str, Any] | None:
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "HS256")

        if alg == "HS256" and settings.supabase_jwt_secret:
            issuer = _supabase_issuer(settings)
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=settings.supabase_jwt_audience,
                issuer=issuer,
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
        if key is None and kid:
            # Supabase can rotate keys. Refresh once before rejecting the session.
            jwks = _fetch_supabase_jwks(jwks_url, force_refresh=True)
            key = _select_jwks_key(jwks, kid)

        if key is None:
            logger.warning("Supabase JWT key not found kid=%s", kid)
            return None

        return jwt.decode(
            token,
            key,
            algorithms=[alg],
            audience=settings.supabase_jwt_audience,
            issuer=issuer,
        )
    except Exception as exc:
        logger.warning(
            "Supabase JWT validation failed alg=%s error=%s",
            locals().get("alg", "unknown"),
            exc.__class__.__name__,
        )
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
    if trickee_payload:
        if not _provider_allowed(trickee_payload, settings):
            raise credentials_error
        user = db.get(User, str(trickee_payload["sub"]))
        if not user or not user.is_active or user.deleted_at is not None:
            raise credentials_error
        sid = trickee_payload.get("sid")
        if sid and not active_session(db, sid, user.id):
            raise credentials_error
        if request is not None:
            request.state.workspace_id = sid
        current_user = user
    else:
        current_user = None

    if current_user is None and (settings.auth_required_provider or "").lower() != "google":
        supabase_payload = _decode_supabase_token(token, settings)
        if supabase_payload:
            user = _find_supabase_user(db, supabase_payload)
            if not user or not user.is_active or user.deleted_at is not None:
                if not user:
                    record_supabase_access_request(db, supabase_payload)
                raise _workspace_access_error()
            current_user = user

    if current_user is None:
        if not settings.legacy_auth_enabled:
            raise credentials_error
        raise credentials_error

    if current_user.role == 'finance_partner':
        google_session = bool(trickee_payload and trickee_payload.get('auth_provider') == 'google')
        if not google_session and 'supabase_payload' in locals() and supabase_payload:
            google_session = (supabase_payload.get('app_metadata') or {}).get('provider') == 'google' and any(m.get('method') == 'oauth' for m in supabase_payload.get('amr',[]))
        if not google_session:
            raise HTTPException(403,'Finance access requires Google sign-in')
        if request is not None:
            path=request.url.path
            allowed=path.startswith(settings.api_prefix+'/finance/') or path in {settings.api_prefix+'/auth/me',settings.api_prefix+'/auth/activity',settings.api_prefix+'/auth/logout',settings.api_prefix+'/auth/refresh'}
            if not allowed:raise HTTPException(403,'Finance users can access only their finance workspace')

    if request is not None and getattr(current_user, "access_mode", "full") == "read_only":
        method = request.method.upper()
        mock_sos_path = f"{settings.api_prefix}/admin/mock-sos"
        mock_sos_allowed = request.url.path == mock_sos_path and has_capability(current_user, "mock_sos")
        planning_preview = method == 'POST' and request.url.path == f'{settings.api_prefix}/fleet/planning/week/preview'
        if method not in {"GET", "HEAD", "OPTIONS"} and not mock_sos_allowed and not planning_preview and request.url.path not in {settings.api_prefix + "/auth/activity", settings.api_prefix + "/auth/logout"}:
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

"""
================================================================================
auth.py — Autenticação JWT, Hashing de Senha (bcrypt) e Controle de Acesso (RBAC)
================================================================================
Responsabilidade:
    1. Gerar e verificar hashes de senha com `bcrypt`.
    2. Emitir e validar tokens JWT (`HS256`).
    3. Prover dependências FastAPI para proteger rotas:
         - `obter_usuario_atual`: exige usuário logado (admin ou operador).
         - `exigir_admin`: exige perfil `admin`.
         - `exigir_acesso_leitura_tv`: aceita JWT válido OU `TV_READ_TOKEN`
           (via query param `?k=` ou header `X-TV-Token`) para leitura na TV.
================================================================================
"""

from datetime import datetime, timedelta, timezone
import hmac

import bcrypt
from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import PerfilUsuario, Usuario

ALGORITMO_JWT = "HS256"

# `auto_error=False` permite tratar ausência de token com mensagem clara ou aceitar ?token= / ?k=
esquema_bearer = HTTPBearer(auto_error=False)


def gerar_hash_senha(senha: str) -> str:
    """Gera hash seguro usando bcrypt."""
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_senha(senha_plana: str, senha_hash: str) -> bool:
    """Compara senha em texto plano com o hash salvo no banco."""
    try:
        return bcrypt.checkpw(senha_plana.encode("utf-8"), senha_hash.encode("utf-8"))
    except ValueError:
        return False


def criar_token_jwt(usuario: Usuario) -> str:
    """Gera JWT assinado com expiração configurada em `JWT_EXPIRE_MINUTES`."""
    agora = datetime.now(timezone.utc)
    payload = {
        "sub": str(usuario.id),
        "email": usuario.email,
        "perfil": usuario.perfil,
        "iat": agora,
        "exp": agora + timedelta(minutes=settings.JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=ALGORITMO_JWT)


def decodificar_token_jwt(token: str) -> dict:
    """Decodifica e valida assinatura/expiração do JWT, ou lança HTTP 401."""
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[ALGORITMO_JWT])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão expirada ou token inválido.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _buscar_usuario_por_token(token: str, db: Session) -> Usuario:
    payload = decodificar_token_jwt(token)
    sub = payload.get("sub")
    if not sub or not str(sub).isdigit():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação inválido.",
        )

    usuario = db.get(Usuario, int(sub))
    if not usuario or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inativo ou não encontrado.",
        )
    return usuario


def obter_usuario_atual(
    credenciais: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    token: str | None = Query(default=None, include_in_schema=False),
    db: Session = Depends(get_db),
) -> Usuario:
    """
    Exige usuário autenticado (admin ou operador) via header `Authorization: Bearer`
    ou query param `?token=` (usado no `<iframe>` de visualização inline de PDF).
    """
    jwt_bruto = credenciais.credentials if credenciais else token
    if not jwt_bruto:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação obrigatória. Faça login para continuar.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _buscar_usuario_por_token(jwt_bruto, db)


def exigir_admin(usuario: Usuario = Depends(obter_usuario_atual)) -> Usuario:
    """Restringe a operação apenas ao perfil `admin`."""
    if usuario.perfil != PerfilUsuario.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores.",
        )
    return usuario


def exigir_acesso_leitura_tv(
    k: str | None = Query(default=None, description="Token fixo de leitura da TV"),
    x_tv_token: str | None = Header(default=None, alias="X-TV-Token"),
    credenciais: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    db: Session = Depends(get_db),
) -> None:
    """
    Libera endpoints de leitura da TV (`/api/ops`, `/api/painel/tv`, `/api/painel/stream`)
    para quem apresentar `TV_READ_TOKEN` válido (via `?k=` ou `X-TV-Token`) OU JWT válido.
    """
    token_tv = k or x_tv_token
    if token_tv and hmac.compare_digest(token_tv, settings.TV_READ_TOKEN):
        return

    if credenciais:
        _buscar_usuario_por_token(credenciais.credentials, db)
        return

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Acesso não autorizado. Informe o token da TV ou faça login.",
    )

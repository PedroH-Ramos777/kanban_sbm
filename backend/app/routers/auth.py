"""
================================================================================
routers/auth.py — Endpoints de Autenticação e Gestão de Usuários
================================================================================
Rotas:
    - POST /api/auth/login    -> autentica email + senha e retorna JWT
    - GET  /api/auth/me       -> retorna dados do usuário logado
    - GET  /api/auth/usuarios -> lista usuários (apenas admin)
    - POST /api/auth/usuarios -> cria operador/admin (apenas admin)
================================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import (
    criar_token_jwt,
    exigir_admin,
    gerar_hash_senha,
    obter_usuario_atual,
    verificar_senha,
)
from app.database import get_db
from app.models import Usuario
from app.schemas import LoginRequest, TokenResponse, UsuarioCreate, UsuarioResponse

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Autentica um usuário ativo e devolve o token JWT."""
    email_normalizado = payload.email.strip().lower()
    usuario = db.query(Usuario).filter(Usuario.email == email_normalizado).first()

    if not usuario or not verificar_senha(payload.senha, usuario.senha_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )

    if not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário inativo. Contate o administrador.",
        )

    token = criar_token_jwt(usuario)
    return TokenResponse(
        access_token=token,
        usuario=UsuarioResponse.model_validate(usuario),
    )


@router.get("/me", response_model=UsuarioResponse)
def meu_perfil(usuario: Usuario = Depends(obter_usuario_atual)):
    """Retorna os dados do usuário autenticado pelo token JWT."""
    return usuario


@router.get("/usuarios", response_model=list[UsuarioResponse])
def listar_usuarios(
    _admin: Usuario = Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Lista os usuários cadastrados (restrito a admin)."""
    return db.query(Usuario).order_by(Usuario.id.asc()).all()


@router.post("/usuarios", response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED)
def criar_usuario(
    payload: UsuarioCreate,
    _admin: Usuario = Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Cadastra um novo operador ou administrador (restrito a admin)."""
    email_normalizado = payload.email.strip().lower()
    existente = db.query(Usuario.id).filter(Usuario.email == email_normalizado).first()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Já existe um usuário cadastrado com o e-mail '{email_normalizado}'.",
        )

    novo = Usuario(
        nome=payload.nome.strip(),
        email=email_normalizado,
        senha_hash=gerar_hash_senha(payload.senha),
        perfil=payload.perfil.value,
        ativo=True,
    )
    db.add(novo)
    db.commit()
    db.refresh(novo)
    return novo

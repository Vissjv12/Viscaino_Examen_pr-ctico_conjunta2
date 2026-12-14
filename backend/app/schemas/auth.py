"""Esquemas de autenticación (registro, login y token JWT)."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class UserRegisterRequest(BaseModel):
    email: EmailStr = Field(..., description="Correo electrónico único del administrador")
    password: str = Field(..., min_length=6, max_length=100, description="Contraseña (mínimo 6 caracteres)")
    role: str = Field(default="Emprendedor", max_length=40)


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(..., description="Correo electrónico registrado")
    password: str = Field(..., min_length=1, description="Contraseña del usuario")


class UserResponse(BaseModel):
    id: str
    email: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class KeycloakCallbackRequest(BaseModel):
    code: str = Field(..., min_length=1, description="Authorization code devuelto por Keycloak")
    redirect_uri: str = Field(..., min_length=1, description="URI de redirección registrada en Keycloak")
    code_verifier: Optional[str] = Field(None, description="Verificador PKCE (S256)")

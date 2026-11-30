from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.errors import Prohibido
from app.models.usuario_model import Usuario
from app.services.usuarios_service import crear_usuario
from app.utils.respuestas import exito

user_bp = Blueprint('user_bp', __name__)


@user_bp.post("/api/users")
@jwt_required()
def crear_usuario_endpoint():
    """
    Registra un nuevo usuario administrador.
    Solo accesible para administradores autenticados y activos.

    Ex. POST /api/users
    Header: Authorization: Bearer <token>
    Body: {"nombre": "...", "email": "...", "username": "...", "password": "..."}
    """
    usuario = db.session.get(Usuario, int(get_jwt_identity()))
    if not usuario or usuario.perfil != "administrador" or usuario.estatus != "activo":
        raise Prohibido()

    nuevo = crear_usuario(request.get_json(silent=True))

    # Se responde sin la contraseña ni su hash.
    return exito({
        "id": nuevo.id,
        "nombre": nuevo.nombre,
        "email": nuevo.email,
        "username": nuevo.username,
        "perfil": nuevo.perfil,
        "estatus": nuevo.estatus,
    }, "Usuario creado exitosamente.", 201)

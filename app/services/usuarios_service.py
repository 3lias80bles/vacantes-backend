from sqlalchemy import func

from app import db
from app.errors import ValidacionError
from app.models.usuario_model import Usuario


def _error_validacion(campo, mensaje):
    return ValidacionError(errores=[{"campo": campo, "mensaje": mensaje}])


def _texto_obligatorio(data, campo, limite):
    valor = data.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise _error_validacion(campo, "Es obligatorio y debe ser texto.")

    valor = valor.strip()
    if len(valor) > limite:
        raise _error_validacion(campo, f"No puede superar los {limite} caracteres.")
    return valor


def crear_usuario(data):
    """
    Valida y registra un nuevo usuario administrador.
    El perfil y el estatus son fijos: 'administrador' y 'activo'.
    """
    if not isinstance(data, dict):
        raise _error_validacion("body", "El cuerpo de la solicitud debe ser un JSON válido.")

    nombre = _texto_obligatorio(data, "nombre", 100)
    email = _texto_obligatorio(data, "email", 100).lower()
    username = _texto_obligatorio(data, "username", 30)

    if "@" not in email or "." not in email.split("@")[-1]:
        raise _error_validacion("email", "Debe ser un correo electrónico válido.")

    password = data.get("password")
    if not isinstance(password, str) or len(password) < 6:
        raise _error_validacion("password", "Es obligatoria y debe tener al menos 6 caracteres.")

    # La tabla no tiene índice único en email ni username; se valida aquí.
    if Usuario.query.filter(func.lower(Usuario.email) == email).first():
        raise _error_validacion("email", "Ya existe un usuario con ese correo.")
    if Usuario.query.filter(func.lower(Usuario.username) == username.lower()).first():
        raise _error_validacion("username", "Ya existe un usuario con ese nombre de usuario.")

    usuario = Usuario(
        nombre=nombre,
        email=email,
        username=username,
        perfil="administrador",
        estatus="activo",
    )
    usuario.set_password(password)

    try:
        db.session.add(usuario)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return usuario

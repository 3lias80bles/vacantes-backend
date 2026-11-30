from datetime import date, datetime
from math import isfinite

from sqlalchemy import or_

from app import db
from app.errors import NoEncontrado, Prohibido, ValidacionError
from app.errors import NoEncontrado, Prohibido, ValidacionError
from app.models.vacante_model import Vacante


def _error_validacion(campo, mensaje):
    return ValidacionError(errores=[{"campo": campo, "mensaje": mensaje}])


def _texto_opcional(data, campo, limite=None):
    valor = data.get(campo)
    if valor is None or valor == "":
        return None
    if not isinstance(valor, str):
        raise _error_validacion(campo, "Debe ser texto.")

    valor = valor.strip()
    if not valor:
        return None
    if limite is not None and len(valor) > limite:
        raise _error_validacion(campo, f"No puede superar los {limite} caracteres.")
    return valor


def _validar_nombre(valor):
    if not isinstance(valor, str) or not valor.strip():
        raise _error_validacion("nombre", "El nombre es obligatorio y debe ser texto.")
    valor = valor.strip()
    if len(valor) > 250:
        raise _error_validacion("nombre", "No puede superar los 250 caracteres.")
    return valor


def _validar_descripcion(valor):
    if not isinstance(valor, str) or not valor.strip():
        raise _error_validacion("descripcion", "La descripción es obligatoria y debe ser texto.")
    return valor.strip()


def _validar_sueldo(valor):
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool):
        raise _error_validacion("sueldo", "Debe ser un número válido.")
    try:
        sueldo = float(valor)
    except (ValueError, TypeError, OverflowError):
        raise _error_validacion("sueldo", "Debe ser un número válido.")
    if not isfinite(sueldo):
        raise _error_validacion("sueldo", "Debe ser un número finito.")
    if sueldo < 0:
        raise _error_validacion("sueldo", "No puede ser negativo.")
    return sueldo


def _validar_fecha_publicacion(valor):
    if valor is None:
        return None
    if not isinstance(valor, str) or not valor:
        raise _error_validacion("fecha_publicacion", "Debe tener el formato YYYY-MM-DD.")
    try:
        fecha = datetime.strptime(valor, "%Y-%m-%d").date()
    except ValueError:
        raise _error_validacion("fecha_publicacion", "Debe tener el formato YYYY-MM-DD.")
    if fecha.isoformat() != valor:
        raise _error_validacion("fecha_publicacion", "Debe tener el formato YYYY-MM-DD.")
    return fecha


def _validar_activa(valor):
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str) and valor.strip().lower() in ("true", "false"):
        return valor.strip().lower() == "true"
    raise _error_validacion("activa", "Debe ser booleano (true o false).")


def buscar_vacantes(palabra_clave):
    """
    Busca vacantes por coincidencias parciales en sus campos de texto.

    Args:
        palabra_clave (str): Texto que se desea buscar.

    Returns:
        list[Vacante]: Vacantes que coinciden con la búsqueda.
    """
    termino = palabra_clave.strip()

    if not termino:
        return []

    patron = f"%{termino}%"

    consulta = Vacante.query.filter(
        or_(
            Vacante.nombre.ilike(patron),
            Vacante.descripcion.ilike(patron),
            Vacante.detalle.ilike(patron),
            Vacante.categoria.ilike(patron),
            Vacante.ubicacion.ilike(patron),
            Vacante.tipo_empleo.ilike(patron),
        )
    )

    # Considerar únicamente vacantes que ya tienen fecha de publicación
    # y cuya fecha no es posterior al día actual.
    consulta = consulta.filter(
        Vacante.fecha_publicacion.isnot(None),
        Vacante.fecha_publicacion <= date.today(),
        Vacante.activa.isnot(False),
    )

    return consulta.order_by(
        Vacante.fecha_publicacion.desc(),
        Vacante.id.desc(),
    ).all()

def listar_vacantes(page=1):
    """
    Obtiene el listado paginado de vacantes publicadas.

    Args:
        page (int): Número de página solicitada.

    Returns:
        Pagination: Objeto de paginación de Flask-SQLAlchemy.
    """
    limite = 4

    consulta = Vacante.query.filter(
        Vacante.fecha_publicacion.isnot(None),
        Vacante.fecha_publicacion <= date.today(),
        Vacante.activa.isnot(False),
    )

    consulta = consulta.order_by(
        Vacante.fecha_publicacion.desc(),
        Vacante.id.desc(),
    )

    return consulta.paginate(
        page=page,
        per_page=limite,
        error_out=False,
    )

def obtener_vacante_por_id(vacante_id):
    """
    Obtiene una vacante visible para el público mediante su identificador.

    Args:
        vacante_id (int): Identificador de la vacante.

    Returns:
        Vacante | None: La vacante encontrada, o None si no existe
        o está desactivada.
    """
    # Las vacantes desactivadas no se muestran en la consulta pública.
    # "IS NOT false" también acepta las que no tienen valor en 'activa'.
    return Vacante.query.filter(
        Vacante.id == vacante_id,
        Vacante.activa.isnot(False),
    ).first()

def filtrar_vacantes(categoria=None, ubicacion=None, tipo_empleo=None):
    """
    Obtiene las vacantes que coinciden con los filtros indicados.
    Los filtros vacíos se ignoran.
    """
    consulta = Vacante.query.filter(Vacante.activa.isnot(False))

    if categoria:
        consulta = consulta.filter(Vacante.categoria.ilike(f"%{categoria}%"))
    if ubicacion:
        consulta = consulta.filter(Vacante.ubicacion.ilike(f"%{ubicacion}%"))
    if tipo_empleo:
        consulta = consulta.filter(Vacante.tipo_empleo.ilike(f"%{tipo_empleo}%"))

    return consulta.all()

def listar_vacantes_admin(id_usuario):
    """
    Obtiene todas las vacantes del administrador indicado,
    activas e inactivas. Lista vacía si no tiene ninguna.
    """
    return Vacante.query.filter(
        Vacante.id_usuario == id_usuario,
    ).order_by(Vacante.id.desc()).all()

def crear_vacante(data, administrador_id=None):
    """
    Valida y registra una nueva vacante en la base de datos.
    """
    if not isinstance(data, dict):
        raise _error_validacion("body", "El cuerpo de la solicitud debe ser un objeto JSON válido.")

    nombre = _validar_nombre(data.get("nombre"))
    descripcion = _validar_descripcion(data.get("descripcion"))
    sueldo_val = _validar_sueldo(data.get("sueldo"))
    fecha_raw = data.get("fecha_publicacion")
    fecha_pub = (
        date.today()
        if fecha_raw is None or fecha_raw == ""
        else _validar_fecha_publicacion(fecha_raw)
    )
    activa = _validar_activa(data.get("activa", True))

    detalle = _texto_opcional(data, "detalle")
    categoria = _texto_opcional(data, "categoria", 100)
    ubicacion = _texto_opcional(data, "ubicacion", 150)
    tipo_empleo = _texto_opcional(data, "tipo_empleo", 50)
    contacto = _texto_opcional(data, "contacto")

    nueva_vacante = Vacante(
        fecha_publicacion=fecha_pub,
        nombre=nombre,
        descripcion=descripcion,
        detalle=detalle,
        categoria=categoria,
        ubicacion=ubicacion,
        tipo_empleo=tipo_empleo,
        sueldo=sueldo_val,
        contacto=contacto,
        activa=activa,
        id_usuario=administrador_id,
    )

    try:
        db.session.add(nueva_vacante)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return nueva_vacante


def actualizar_vacante(vacante_id, administrador_id, data):
    """Valida y actualiza únicamente los campos enviados por su propietario."""
    if not isinstance(data, dict):
        raise _error_validacion("body", "El cuerpo de la solicitud debe ser un objeto JSON válido.")
    if not data:
        raise _error_validacion("body", "Debe enviar al menos un campo para actualizar.")

    campos_permitidos = {
        "nombre", "descripcion", "detalle", "categoria", "ubicacion",
        "tipo_empleo", "sueldo", "contacto", "activa", "fecha_publicacion",
    }
    campos_no_permitidos = data.keys() - campos_permitidos
    if campos_no_permitidos:
        campo = sorted(campos_no_permitidos)[0]
        raise _error_validacion(campo, "Este campo no se puede actualizar.")

    vacante = Vacante.query.filter_by(id=vacante_id).first()
    if vacante is None:
        raise NoEncontrado("Vacante no encontrada.")
    if vacante.id_usuario != administrador_id:
        raise Prohibido()

    cambios = {}
    for campo, valor in data.items():
        if campo == "nombre":
            cambios[campo] = _validar_nombre(valor)
        elif campo == "descripcion":
            cambios[campo] = _validar_descripcion(valor)
        elif campo == "sueldo":
            cambios[campo] = _validar_sueldo(valor)
        elif campo == "fecha_publicacion":
            cambios[campo] = _validar_fecha_publicacion(valor)
        elif campo == "activa":
            cambios[campo] = _validar_activa(valor)
        elif campo in {"detalle", "categoria", "ubicacion", "tipo_empleo", "contacto"}:
            limite = {"categoria": 100, "ubicacion": 150, "tipo_empleo": 50}.get(campo)
            cambios[campo] = _texto_opcional(data, campo, limite)

    for campo, valor in cambios.items():
        setattr(vacante, campo, valor)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return vacante

def eliminar_vacante(vacante_id, id_usuario):
    """
    Elimina una vacante del administrador indicado (borrado lógico).
    La vacante queda con activa = False y deja de verse en las consultas públicas.
    """
    vacante = obtener_vacante_por_id(vacante_id)

    # Inexistente o ya eliminada responden igual.
    if vacante is None:
        raise NoEncontrado("Vacante no encontrada.")
    if vacante.id_usuario != id_usuario:
        raise Prohibido("No tienes permiso para eliminar esta vacante.")

    try:
        vacante.activa = False
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return vacante

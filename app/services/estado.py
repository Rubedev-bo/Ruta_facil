from decimal import Decimal, InvalidOperation
from flask import g
from app.extensions import db
from app.models.operacion import HistorialEstadoServicio, Servicio, Solicitud
from app.models.seguridad import Rol, UsuarioRol, Usuario

# Alias de compatibilidad para llamadas existentes de otros módulos.
ALIASES = {"Nueva": "Pendiente", "Borrador": "Asignado",
           "Confirmado": "Asignado", "En Curso": "En Ruta", "Anulado": "Cancelado"}
ESTADOS = ("Pendiente", "Asignado", "En Ruta", "Finalizado", "Liquidado")
TRANSITIONS = {
    "Pendiente": {"Asignado", "Cancelado"},
    "Asignado": {"En Ruta", "Cancelado"},
    "En Ruta": {"Finalizado"},
    "Finalizado": {"Liquidado"},
}

def normalizar_estado(estado):
    return ALIASES.get(estado, estado)

def es_administrador(usuario_id, empresa_id):
    if not usuario_id:
        return False
    return db.session.query(Rol.id).join(
        UsuarioRol, UsuarioRol.rol_id == Rol.id
    ).join(Usuario, Usuario.id == UsuarioRol.usuario_id).filter(
        Usuario.id == usuario_id, Usuario.empresa_id == empresa_id,
        Usuario.activo.is_(True), Rol.nombre == "Administrador"
    ).first() is not None

def _odometro(valor):
    if valor is None:
        raise ValueError("El odómetro es obligatorio")
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Odómetro inválido")
    if not numero.is_finite() or not 0 <= numero <= Decimal("9999999999.99"):
        raise ValueError("El odómetro debe ser un número no negativo")
    return numero.quantize(Decimal("0.01"))

def cambiar_estado(servicio, nuevo_estado, usuario_id=None, motivo=None, force=False, odometro=None):
    anterior_real = servicio.estado
    anterior = normalizar_estado(anterior_real)
    nuevo_estado = normalizar_estado(nuevo_estado)
    motivo = (motivo or "").strip()
    if getattr(g, "empresa_id", None) != servicio.empresa_id:
        raise ValueError("Servicio fuera de la empresa activa")
    if anterior in {"Liquidado", "Cancelado"}:
        raise ValueError("Un servicio cerrado o cancelado es inmutable")
    if nuevo_estado not in (*ESTADOS, "Cancelado"):
        raise ValueError("Estado destino inválido")
    if anterior == nuevo_estado:
        raise ValueError("El servicio ya tiene ese estado")
    if nuevo_estado == "Cancelado":
        if anterior not in {"Pendiente", "Asignado"}:
            raise ValueError("Solo se puede cancelar desde Pendiente o Asignado")
        if not motivo:
            raise ValueError("La cancelación requiere motivo")
    if force and (not motivo or not es_administrador(usuario_id, servicio.empresa_id)):
        raise ValueError("La excepción requiere administrador y motivo auditado")
    if nuevo_estado not in TRANSITIONS.get(anterior, set()) and not force:
        raise ValueError(f"Transición no válida: {anterior} -> {nuevo_estado}")
    if nuevo_estado == "En Ruta":
        servicio.odometro_inicial = _odometro(odometro)
        servicio.odometro_final = None
    elif nuevo_estado == "Finalizado":
        final = _odometro(odometro)
        if servicio.odometro_inicial is None or final < servicio.odometro_inicial:
            raise ValueError("Registre el odómetro inicial; el final no puede ser menor")
        servicio.odometro_final = final
    elif nuevo_estado == "Liquidado":
        if servicio.odometro_inicial is None or servicio.odometro_final is None:
            raise ValueError("No se puede liquidar sin ambos odómetros")
    elif nuevo_estado in {"Pendiente", "Asignado"}:
        servicio.odometro_inicial = None
        servicio.odometro_final = None
    servicio.estado = nuevo_estado
    solicitud = Solicitud.query.filter_by(id=servicio.solicitud_id, empresa_id=servicio.empresa_id).first()
    if solicitud:
        solicitud.estado = nuevo_estado
    db.session.add(HistorialEstadoServicio(
        empresa_id=servicio.empresa_id, servicio_id=servicio.id,
        estado_anterior=anterior_real, estado_nuevo=nuevo_estado,
        motivo=motivo or None, usuario_id=usuario_id
    ))
    return servicio

def transicionar_estado(servicio_id: int, nuevo_estado: str, usuario_id: int,
                        odometro: float = None, motivo: str = None, force=False) -> Servicio:
    servicio = Servicio.query.filter_by(id=servicio_id, empresa_id=g.empresa_id).with_for_update().first()
    if servicio is None:
        raise ValueError("Servicio no encontrado")
    return cambiar_estado(servicio, nuevo_estado, usuario_id, motivo, force, odometro)

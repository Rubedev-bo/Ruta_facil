from flask import Blueprint, current_app, g, jsonify, request, send_from_directory
from marshmallow import ValidationError
from sqlalchemy import text
from app.extensions import db
from app.models.empresa import Empresa
from app.models.flota import Vehiculo, Chofer
from app.models.operacion import (AlternativaSugerida, PaqueteTuristico, Servicio,
                                   Solicitud, HistorialEstadoServicio)
from app.schemas.servicio import AsignacionSchema, CambioEstadoSchema
from app.schemas.solicitud import SolicitudSchema
from app.services.asignacion import generar_alternativas
from app.services.estado import normalizar_estado, transicionar_estado, es_administrador
from app.services.liquidacion import cerrar_liquidacion, conciliar_liquidacion
from app.utils.decorators import roles_required

bp = Blueprint("operaciones", __name__)

def _solicitud(solicitud_id, lock=False):
    q = Solicitud.query.filter_by(id=solicitud_id, empresa_id=g.empresa_id)
    return (q.with_for_update() if lock else q).first_or_404()

def _servicio(solicitud_id):
    return Servicio.query.filter_by(empresa_id=g.empresa_id, solicitud_id=solicitud_id).first()

def _pendiente(s):
    if normalizar_estado(s.estado) != "Pendiente" or _servicio(s.id):
        raise ValueError("La solicitud ya no está pendiente")

def _paquete(paquete_id, empresa_id):
    p = PaqueteTuristico.query.filter_by(id=paquete_id, empresa_id=empresa_id, activo=True).first()
    if not p:
        raise ValueError("Paquete turístico no disponible")
    return p

def _numero(v):
    return float(v) if v is not None else None

def _json_servicio(s):
    if s is None:
        return None
    return dict(id=s.id, estado=normalizar_estado(s.estado), vehiculo_id=s.vehiculo_id,
                chofer_id=s.chofer_id, costo_estimado=_numero(s.costo_estimado),
                odometro_inicial=_numero(s.odometro_inicial), odometro_final=_numero(s.odometro_final),
                motivo=s.motivo)

def _json_solicitud(s, servicio=None):
    p = PaqueteTuristico.query.filter_by(id=s.paquete_id, empresa_id=s.empresa_id).first()
    return dict(id=s.id, paquete_id=s.paquete_id, paquete=p.nombre if p else "",
                cliente_nombre=s.cliente_nombre, cliente_telefono=s.cliente_telefono,
                pasajeros=s.pasajeros, personas_derecho_viatico=s.personas_derecho_viatico,
                hotel_nombre=s.hotel_nombre, hotel_latitud=_numero(s.hotel_latitud),
                hotel_longitud=_numero(s.hotel_longitud), salida=s.salida.isoformat(),
                retorno=s.retorno.isoformat(), observaciones=s.observaciones,
                estado=normalizar_estado(servicio.estado if servicio else s.estado),
                servicio=_json_servicio(servicio))

def _etiquetas(item):
    v = Vehiculo.query.filter_by(id=item["vehiculo_id"], empresa_id=g.empresa_id).first()
    c = Chofer.query.filter_by(id=item["chofer_id"], empresa_id=g.empresa_id).first()
    return dict(item, placa=v.placa if v else "", chofer=c.nombre if c else "",
                capacidad=v.capacidad if v else None)

def crear_solicitud(data: dict, empresa_id: int) -> Solicitud:
    if empresa_id != getattr(g, "empresa_id", None):
        raise ValueError("Empresa no autorizada")
    _paquete(data["paquete_id"], empresa_id)
    s = Solicitud(empresa_id=empresa_id, estado="Pendiente", **data)
    db.session.add(s)
    db.session.flush()
    return s

def confirmar_asignacion(solicitud_id: int, alternativa_id: int, usuario_id: int,
                         motivo_sustitucion: str = None, *, vehiculo_id=None, chofer_id=None) -> Servicio:
    # Serializa asignaciones de este módulo dentro de la empresa.
    Empresa.query.filter_by(id=g.empresa_id).with_for_update().one()
    s = _solicitud(solicitud_id, lock=True)
    _pendiente(s)
    motivo = (motivo_sustitucion or "").strip()
    a = None
    if alternativa_id is not None:
        a = AlternativaSugerida.query.filter_by(id=alternativa_id, solicitud_id=s.id,
                                                empresa_id=g.empresa_id).first()
        if a is None:
            raise ValueError("Alternativa no encontrada; recalcule el Top 3")
        vehiculo_id = vehiculo_id if vehiculo_id is not None else a.vehiculo_id
        chofer_id = chofer_id if chofer_id is not None else a.chofer_id
    if vehiculo_id is None or chofer_id is None:
        raise ValueError("Seleccione vehículo y chofer")
    # Reutiliza el algoritmo DEV1 para validar disponibilidad, documentación,
    # capacidad, descanso y costos actuales, incluso fuera del Top 3.
    opciones = generar_alternativas(s.id, limite=None)
    elegido = next((r for r in opciones if r["vehiculo_id"] == vehiculo_id
                    and r["chofer_id"] == chofer_id), None)
    if elegido is None:
        raise ValueError("La combinación ya no es elegible o disponible")
    sugerido = (a is not None and vehiculo_id == a.vehiculo_id and chofer_id == a.chofer_id)
    if a is None:
        sugerido = any(r["vehiculo_id"] == vehiculo_id and r["chofer_id"] == chofer_id
                       for r in opciones[:3])
    if not sugerido and not motivo:
        raise ValueError("La sustitución requiere una justificación obligatoria")
    servicio = Servicio(
        empresa_id=g.empresa_id, solicitud_id=s.id, vehiculo_id=vehiculo_id, chofer_id=chofer_id,
        estado="Asignado", distancia_a_km=elegido["distancia_a_km"],
        distancia_b_km=elegido["distancia_b_km"], costo_estimado=elegido["costo_estimado"],
        duracion_estimada_min=elegido["duracion_estimada_min"], ruta_geometry=elegido["geometry"],
        motivo=motivo or None)
    s.estado = "Asignado"
    db.session.add(servicio)
    db.session.flush()
    db.session.add(HistorialEstadoServicio(empresa_id=g.empresa_id, servicio_id=servicio.id,
                         estado_anterior="Pendiente", estado_nuevo="Asignado",
                         usuario_id=usuario_id, motivo=motivo or None))
    return servicio

@bp.get("/panel")
def panel():
    return send_from_directory(current_app.static_folder, "operaciones_dev2.html")

@bp.get("/paquetes")
@roles_required("Administrador", "Operador")
def paquetes():
    return jsonify([dict(id=p.id, nombre=p.nombre) for p in PaqueteTuristico.query.filter_by(
        empresa_id=g.empresa_id, activo=True).order_by(PaqueteTuristico.nombre).all()])

@bp.post("/solicitudes", endpoint="crear_solicitud")
@roles_required("Administrador", "Operador")
def crear_solicitud_api():
    try:
        data = SolicitudSchema().load(request.get_json(silent=True) or {})
        s = crear_solicitud(data, g.empresa_id)
        resultado = _json_solicitud(s)
        db.session.commit()
    except (ValidationError, ValueError) as exc:
        db.session.rollback()
        return jsonify({"error": exc.messages if isinstance(exc, ValidationError) else str(exc)}), 422
    return jsonify(resultado), 201

@bp.get("/solicitudes")
@roles_required("Administrador", "Operador")
def listar_solicitudes():
    servicios = {x.solicitud_id: x for x in Servicio.query.filter_by(empresa_id=g.empresa_id).all()}
    return jsonify([_json_solicitud(s, servicios.get(s.id)) for s in Solicitud.query.filter_by(
        empresa_id=g.empresa_id).order_by(Solicitud.id.desc()).all()])

@bp.get("/solicitudes/<int:solicitud_id>")
@roles_required("Administrador", "Operador")
def obtener_solicitud(solicitud_id):
    s = _solicitud(solicitud_id)
    return jsonify(_json_solicitud(s, _servicio(s.id)))

@bp.put("/solicitudes/<int:solicitud_id>")
@roles_required("Administrador", "Operador")
def actualizar_solicitud(solicitud_id):
    s = _solicitud(solicitud_id, lock=True)
    try:
        _pendiente(s)
        data = SolicitudSchema().load(request.get_json(silent=True) or {})
        _paquete(data["paquete_id"], g.empresa_id)
        for k, v in data.items():
            setattr(s, k, v)
        AlternativaSugerida.query.filter_by(empresa_id=g.empresa_id, solicitud_id=s.id).delete()
        resultado = _json_solicitud(s)
        db.session.commit()
    except (ValidationError, ValueError) as exc:
        db.session.rollback()
        return jsonify({"error": exc.messages if isinstance(exc, ValidationError) else str(exc)}), 422
    return jsonify(resultado)

@bp.post("/solicitudes/<int:solicitud_id>/alternativas")
@roles_required("Administrador", "Operador")
def alternativas(solicitud_id):
    s = _solicitud(solicitud_id, lock=True)
    try:
        _pendiente(s)
        ranking = generar_alternativas(s.id)
        AlternativaSugerida.query.filter_by(empresa_id=g.empresa_id, solicitud_id=s.id).delete()
        resultado = []
        for index, item in enumerate(ranking, start=1):
            a = AlternativaSugerida(empresa_id=g.empresa_id, solicitud_id=s.id,
                vehiculo_id=item["vehiculo_id"], chofer_id=item["chofer_id"],
                costo_estimado=item["costo_estimado"], ranking=index)
            db.session.add(a)
            db.session.flush()
            resultado.append(dict(_etiquetas(item), alternativa_id=a.id, ranking=index))
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 422
    return jsonify(resultado)

@bp.get("/solicitudes/<int:solicitud_id>/candidatos")
@roles_required("Administrador", "Operador")
def candidatos(solicitud_id):
    s = _solicitud(solicitud_id)
    try:
        _pendiente(s)
        return jsonify([_etiquetas(r) for r in generar_alternativas(s.id, limite=None)])
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422

@bp.post("/solicitudes/<int:solicitud_id>/asignar")
@roles_required("Administrador", "Operador")
def asignar(solicitud_id):
    try:
        data = AsignacionSchema().load(request.get_json(silent=True) or {})
        s = confirmar_asignacion(solicitud_id, data["alternativa_id"], g.usuario_id,
                    data["motivo_sustitucion"], vehiculo_id=data["vehiculo_id"], chofer_id=data["chofer_id"])
        resultado = _json_servicio(s)
        db.session.commit()
    except (ValidationError, ValueError) as exc:
        db.session.rollback()
        return jsonify({"error": exc.messages if isinstance(exc, ValidationError) else str(exc)}), 422
    return jsonify(resultado), 201

@bp.post("/solicitudes/<int:solicitud_id>/cancelar")
@bp.delete("/solicitudes/<int:solicitud_id>")
@roles_required("Administrador", "Operador")
def cancelar(solicitud_id):
    s = _solicitud(solicitud_id, lock=True)
    datos = request.get_json(silent=True) or {}
    motivo = datos.get("motivo")
    if not isinstance(motivo, str) or not motivo.strip() or len(motivo) > 4000:
        return jsonify({"error": "Se requiere motivo de cancelación (máximo 4000 caracteres)"}), 422
    try:
        servicio = _servicio(s.id)
        if servicio:
            transicionar_estado(servicio.id, "Cancelado", g.usuario_id, motivo=motivo)
        else:
            if normalizar_estado(s.estado) != "Pendiente":
                raise ValueError("Solo se puede cancelar una solicitud pendiente o asignada")
            s.estado = "Cancelado"
            db.session.execute(text("INSERT INTO auditoria (empresa_id, usuario_id, accion, entidad, entidad_id, motivo) "
                                    "VALUES (:e, :u, 'Cancelar', 'solicitudes', :s, :m)"),
                               dict(e=g.empresa_id, u=g.usuario_id, s=s.id, m=motivo.strip()))
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 422
    return jsonify({"id": solicitud_id, "estado": "Cancelado"})

@bp.post("/servicios/<int:servicio_id>/estado")
@roles_required("Administrador", "Operador")
def estado(servicio_id):
    try:
        data = CambioEstadoSchema().load(request.get_json(silent=True) or {})
        if data["cancelacion_retroceso"] and not es_administrador(g.usuario_id, g.empresa_id):
            return jsonify({"error": "Solo el administrador puede autorizar excepciones"}), 403
        if normalizar_estado(data["estado"]) == "Liquidado":
            # La liquidación pertenece al flujo contable del equipo (DEV3).
            return jsonify({"error": "Cierre el servicio mediante el módulo de liquidaciones"}), 422
        s = transicionar_estado(servicio_id, data["estado"], g.usuario_id, data["odometro"],
                               data["motivo"], data["cancelacion_retroceso"])
        resultado = _json_servicio(s)
        db.session.commit()
    except (ValidationError, ValueError) as exc:
        db.session.rollback()
        return jsonify({"error": exc.messages if isinstance(exc, ValidationError) else str(exc)}), 422
    return jsonify(resultado)

# Se mantienen las rutas de liquidación existentes para el DEV3.
@bp.post("/servicios/<int:servicio_id>/liquidacion")
@roles_required("Administrador", "Operador")
def liquidacion(servicio_id):
    servicio = Servicio.query.filter_by(id=servicio_id, empresa_id=g.empresa_id).first_or_404()
    try:
        liquidacion = conciliar_liquidacion(servicio, g.empresa_id)
        db.session.flush()
        resultado = {"id": liquidacion.id, "monto_total": float(liquidacion.monto_total), "cerrado": liquidacion.cerrado}
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 422
    return jsonify(resultado)

@bp.post("/liquidaciones/<int:liquidacion_id>/cerrar")
@roles_required("Administrador")
def cerrar(liquidacion_id):
    from app.models.costos import Liquidacion
    l = Liquidacion.query.filter_by(id=liquidacion_id, empresa_id=g.empresa_id).first_or_404()
    try:
        s = Servicio.query.filter_by(id=l.servicio_id, empresa_id=g.empresa_id).with_for_update().first_or_404()
        if normalizar_estado(s.estado) != "Finalizado" or s.odometro_inicial is None or s.odometro_final is None:
            raise ValueError("El servicio debe estar finalizado y tener ambos odómetros")
        cerrar_liquidacion(l)
        if normalizar_estado(s.estado) != "Liquidado":
            transicionar_estado(s.id, "Liquidado", g.usuario_id)
        solicitud = _solicitud(s.solicitud_id)
        solicitud.estado = "Liquidado"
        resultado = {"id": l.id, "cerrado": l.cerrado}
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 422
    return jsonify(resultado)

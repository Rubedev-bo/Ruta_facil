from flask import Blueprint, g, jsonify, render_template, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.extensions import db
from app.models.costos import Liquidacion
from app.models.operacion import AlternativaSugerida, PaqueteTuristico, Servicio, Solicitud
from app.schemas.servicio import AsignacionSchema, CambioEstadoSchema
from app.schemas.solicitud import SolicitudSchema
from app.services.asignacion import generar_alternativas
from app.services.estado import cambiar_estado
from app.services.liquidacion import cerrar_liquidacion, conciliar_liquidacion
from app.utils.decorators import roles_required
from app.utils.web_auth import page_required

bp = Blueprint("operaciones", __name__)
pages_bp = Blueprint("operaciones_pages", __name__, template_folder="templates")


@pages_bp.get("/operaciones/liquidaciones")
@page_required("Administrador", "Operador")
def liquidaciones_page():
    return render_template("operaciones/liquidaciones.html", active_page="liquidaciones")

@bp.post("/solicitudes")
@roles_required("Administrador", "Operador")
def crear_solicitud():
    try:
        data = SolicitudSchema().load(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.messages}), 400
    paquete = PaqueteTuristico.query.filter_by(
        id=data["paquete_id"], empresa_id=g.empresa_id
    ).first()
    if not paquete:
        return jsonify({"error": "Paquete no encontrado"}), 404
    solicitud = Solicitud(empresa_id=g.empresa_id, **data)
    db.session.add(solicitud)
    db.session.commit()
    return jsonify({"id": solicitud.id}), 201


@bp.get("/solicitudes")
@roles_required("Administrador", "Operador")
def listar_solicitudes():
    return jsonify(
        [
            {
                "id": s.id,
                "pasajeros": s.pasajeros,
                "estado": s.estado,
                "salida": s.salida.isoformat(),
            }
            for s in Solicitud.query.filter_by(empresa_id=g.empresa_id).all()
        ]
    )


@bp.post("/solicitudes/<int:solicitud_id>/alternativas")
@roles_required("Administrador", "Operador")
def alternativas(solicitud_id):
    solicitud = Solicitud.query.filter_by(id=solicitud_id, empresa_id=g.empresa_id).first_or_404()
    try:
        ranking = generar_alternativas(solicitud.id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422
    AlternativaSugerida.query.filter_by(
        empresa_id=g.empresa_id,
        solicitud_id=solicitud.id,
    ).delete()
    for index, item in enumerate(ranking, start=1):
        db.session.add(
            AlternativaSugerida(
                empresa_id=g.empresa_id,
                solicitud_id=solicitud.id,
                vehiculo_id=item["vehiculo_id"],
                chofer_id=item["chofer_id"],
                costo_estimado=item["costo_estimado"],
                ranking=index,
            )
        )
    db.session.commit()
    return jsonify(ranking)


@bp.post("/solicitudes/<int:solicitud_id>/asignar")
@roles_required("Administrador", "Operador")
def asignar(solicitud_id):
    try:
        data = AsignacionSchema().load(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.messages}), 400
    solicitud = Solicitud.query.filter_by(id=solicitud_id, empresa_id=g.empresa_id).first_or_404()
    servicio = Servicio.query.filter_by(
        empresa_id=g.empresa_id,
        solicitud_id=solicitud.id,
    ).first()
    if servicio:
        return jsonify({"error": "La solicitud ya fue asignada"}), 409
    try:
        ranking = generar_alternativas(solicitud.id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422
    elegido = next(
        (
            r
            for r in ranking
            if r["vehiculo_id"] == data["vehiculo_id"] and r["chofer_id"] == data["chofer_id"]
        ),
        None,
    )
    if not elegido:
        return jsonify(
            {"error": "La combinación no está dentro de las alternativas elegibles"}
        ), 422
    servicio = Servicio(
        empresa_id=g.empresa_id,
        solicitud_id=solicitud.id,
        vehiculo_id=data["vehiculo_id"],
        chofer_id=data["chofer_id"],
        distancia_a_km=elegido["distancia_a_km"],
        distancia_b_km=elegido["distancia_b_km"],
        costo_estimado=elegido["costo_estimado"],
        duracion_estimada_min=elegido["duracion_estimada_min"],
        ruta_geometry=elegido["geometry"],
    )
    db.session.add(servicio)
    db.session.commit()
    return jsonify({"id": servicio.id, "estado": servicio.estado}), 201


@bp.post("/servicios/<int:servicio_id>/estado")
@roles_required("Administrador", "Operador")
def estado(servicio_id):
    try:
        data = CambioEstadoSchema().load(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.messages}), 400
    servicio = Servicio.query.filter_by(id=servicio_id, empresa_id=g.empresa_id).first_or_404()
    try:
        cambiar_estado(
            servicio,
            data["estado"],
            usuario_id=int(get_jwt_identity()),
            motivo=data["motivo"],
            force=data["cancelacion_retroceso"],
        )
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 422
    return jsonify({"id": servicio.id, "estado": servicio.estado})


@bp.post("/servicios/<int:servicio_id>/liquidacion")
@roles_required("Administrador", "Operador")
def liquidacion(servicio_id):
    servicio = Servicio.query.filter_by(id=servicio_id, empresa_id=g.empresa_id).first_or_404()
    try:
        liquidacion = conciliar_liquidacion(servicio, g.empresa_id)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 422
    return jsonify(
        {
            "id": liquidacion.id,
            "monto_total": float(liquidacion.monto_total),
            "cerrado": liquidacion.cerrado,
        }
    )


@bp.post("/liquidaciones/<int:liquidacion_id>/cerrar")
@roles_required("Administrador")
def cerrar(liquidacion_id):
    from app.models.costos import Liquidacion

    liquidacion = Liquidacion.query.filter_by(
        id=liquidacion_id, empresa_id=g.empresa_id
    ).first_or_404()
    cerrar_liquidacion(liquidacion)
    db.session.commit()
    return jsonify({"id": liquidacion.id, "cerrado": liquidacion.cerrado})

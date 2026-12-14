from flask import Blueprint, g, jsonify, render_template

from app.models.costos import GastoRuta
from app.models.operacion import Servicio
from app.utils.decorators import roles_required
from app.utils.web_auth import page_required

bp = Blueprint("reportes", __name__)
pages_bp = Blueprint("reportes_pages", __name__, template_folder="templates")


@pages_bp.get("/reportes")
@page_required("Administrador", "Operador")
def reportes_page():
    return render_template("reportes/reportes.html", active_page="reportes")


@bp.get("/costos")
@roles_required("Administrador", "Operador")
def costos():
    servicios = Servicio.query.filter_by(empresa_id=g.empresa_id).all()
    total_estimado = sum((float(s.costo_estimado or 0) for s in servicios), 0.0)
    gastos = sum(
        (float(x.monto) for x in GastoRuta.query.filter_by(empresa_id=g.empresa_id).all()), 0.0
    )
    return jsonify(
        {
            "costo_estimado": round(total_estimado, 2),
            "gastos_reales": round(gastos, 2),
            "desviacion": round(gastos - total_estimado, 2),
        }
    )


@bp.get("/utilizacion")
@roles_required("Administrador", "Operador")
def utilization():
    servicios = Servicio.query.filter_by(empresa_id=g.empresa_id).all()
    por_vehiculo: dict[str, int] = {}
    for servicio in servicios:
        key = str(servicio.vehiculo_id)
        por_vehiculo[key] = por_vehiculo.get(key, 0) + 1
    return jsonify({"servicios_por_vehiculo": por_vehiculo})


@bp.get("/desviaciones")
@roles_required("Administrador", "Operador")
def desviaciones():
    rows = []
    for servicio in Servicio.query.filter_by(empresa_id=g.empresa_id).all():
        gastos = sum(
            (float(x.monto) for x in GastoRuta.query.filter_by(servicio_id=servicio.id).all()), 0.0
        )
        estimado = float(servicio.costo_estimado or 0)
        rows.append(
            {
                "servicio_id": servicio.id,
                "estimado": round(estimado, 2),
                "gastos": round(gastos, 2),
                "desviacion": round(gastos - estimado, 2),
            }
        )
    return jsonify(rows)
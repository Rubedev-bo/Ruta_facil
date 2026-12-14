from datetime import timedelta, timezone
from marshmallow import ValidationError, fields, pre_load, validate, validates_schema
from app.extensions import ma

class SolicitudSchema(ma.Schema):
    paquete_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    cliente_nombre = fields.String(required=True, validate=validate.Length(min=1, max=150))
    cliente_telefono = fields.String(required=True, validate=validate.Length(min=1, max=40))
    pasajeros = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    personas_derecho_viatico = fields.Integer(load_default=0, strict=True, validate=validate.Range(min=0))
    hotel_nombre = fields.String(required=True, validate=validate.Length(min=1, max=150))
    hotel_latitud = fields.Float(required=True, allow_nan=False, validate=validate.Range(min=-90, max=90))
    hotel_longitud = fields.Float(required=True, allow_nan=False, validate=validate.Range(min=-180, max=180))
    salida = fields.DateTime(required=True)
    retorno = fields.DateTime(required=True)
    observaciones = fields.String(load_default="", allow_none=True, validate=validate.Length(max=4000))

    @pre_load
    def normalizar(self, data, **kwargs):
        data = dict(data)
        for alias, campo in (("cantidad_pasajeros", "pasajeros"), ("latitud_hotel", "hotel_latitud"),
                             ("longitud_hotel", "hotel_longitud"), ("nombre_cliente", "cliente_nombre"),
                             ("telefono_cliente", "cliente_telefono")):
            if alias in data:
                if campo in data and data[campo] != data[alias]:
                    raise ValidationError({campo: ["Valores contradictorios"]})
                data[campo] = data.pop(alias)
        for campo in ("pasajeros", "paquete_id", "personas_derecho_viatico"):
            if isinstance(data.get(campo), bool):
                raise ValidationError({campo: ["Debe ser un número entero"]})
        for campo in ("cliente_nombre", "cliente_telefono", "hotel_nombre", "observaciones"):
            if isinstance(data.get(campo), str):
                data[campo] = data[campo].strip()
        return data

    @validates_schema
    def validar_fechas(self, data, **kwargs):
        zona = timezone(timedelta(hours=-4))
        for campo in ("salida", "retorno"):
            if data[campo].tzinfo is None:
                data[campo] = data[campo].replace(tzinfo=zona)
        if data["retorno"] <= data["salida"]:
            raise ValidationError({"retorno": ["Debe ser posterior a la salida"]})

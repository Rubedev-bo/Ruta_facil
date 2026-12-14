from marshmallow import ValidationError, fields, validate, validates_schema
from app.extensions import ma

class AsignacionSchema(ma.Schema):
    alternativa_id = fields.Integer(load_default=None, allow_none=True, strict=True, validate=validate.Range(min=1))
    vehiculo_id = fields.Integer(load_default=None, allow_none=True, strict=True, validate=validate.Range(min=1))
    chofer_id = fields.Integer(load_default=None, allow_none=True, strict=True, validate=validate.Range(min=1))
    motivo_sustitucion = fields.String(load_default=None, allow_none=True, validate=validate.Length(max=4000))

    @validates_schema
    def validar(self, data, **kwargs):
        if not data["alternativa_id"] and not (data["vehiculo_id"] and data["chofer_id"]):
            raise ValidationError("Seleccione una alternativa o una combinación completa")

class CambioEstadoSchema(ma.Schema):
    estado = fields.String(required=True)
    motivo = fields.String(load_default=None, allow_none=True, validate=validate.Length(max=4000))
    cancelacion_retroceso = fields.Boolean(load_default=False)
    odometro = fields.Decimal(load_default=None, allow_none=True, places=2, allow_nan=False,
                              validate=validate.Range(min=0, max=9999999999.99))

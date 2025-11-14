from flask_sqlalchemy import SQLAlchemy
import pytz
from datetime import datetime, date

tz_colombia = pytz.timezone("America/Bogota")

def ahora_colombia():
    return datetime.now(tz_colombia)

db = SQLAlchemy()

class Area(db.Model):
    __tablename__ = 'areas' #los __ son para atributos especiales de python es decir reservados
    
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False, unique=True)
    codigo = db.Column(db.String(10), nullable=False, unique=True)
    # ejemplo de codigo: fisicoquimica, diagnosticos, mantenimiento, calidad

class Usuario(db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    usuario = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.String(20), nullable=False)  # admin, operador, consulta

    # si el usuario pertenece a un área específica (opcional)
    area_id = db.Column(db.Integer, db.ForeignKey("areas.id"), nullable=True)
    area = db.relationship("Area")

class Producto(db.Model):
    __tablename__ = "productos"

    id = db.Column(db.Integer, primary_key=True)

    codigo_raw = db.Column(db.String(100), nullable=False)        # ej: HI4015'01
    codigo_normalizado = db.Column(db.String(100), nullable=False) # ej: HI 4015-01

    descripcion = db.Column(db.String(255), nullable=True)
    pais = db.Column(db.String(50), nullable=True)
    volumen_texto = db.Column(db.String(50), nullable=True)

    activo = db.Column(db.Boolean, default=True)


class Lote(db.Model):
    __tablename__ = "lotes"

    id = db.Column(db.Integer, primary_key=True)

    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id"), nullable=False)
    producto = db.relationship("Producto")

    lote = db.Column(db.String(50), nullable=False)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    cantidad = db.Column(db.Integer, default=1)

    area_id = db.Column(db.Integer, db.ForeignKey("areas.id"), nullable=False)
    area = db.relationship("Area")

    creado_en = db.Column(db.DateTime, default=ahora_colombia)

    
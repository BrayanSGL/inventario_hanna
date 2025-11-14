# app.py
from datetime import date, timedelta
from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
)
from flask_bcrypt import Bcrypt

from models import db, Area, Usuario, Producto, Lote
from parse import parse_linea_inventario


# =========================
# Configuración básica
# =========================

app = Flask(__name__)

# Archivo SQLite en la misma carpeta
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///inventario.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# ¡CAMBIA ESTA CLAVE EN PRODUCCIÓN!
app.config["SECRET_KEY"] = "CAMBIA_ESTA_CLAVE_SUPER_SECRETA"

db.init_app(app)
bcrypt = Bcrypt(app)


# =========================
# Decorador login_required
# =========================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


# =========================
# Comando para inicializar BD
# =========================

@app.cli.command("init-db")
def init_db():
    """Inicializa la base de datos y crea datos básicos."""
    with app.app_context():
        db.drop_all()
        db.create_all()

        # Crear áreas por defecto
        areas = [
            ("Físico-química", "fisicoquimica"),
            ("Diagnósticos", "diagnosticos"),
            ("Mantenimiento", "mantenimiento"),
            ("Control de calidad", "calidad"),
        ]
        for nombre, codigo in areas:
            if not Area.query.filter_by(codigo=codigo).first():
                db.session.add(Area(nombre=nombre, codigo=codigo))

        # Crear usuario admin por defecto
        if not Usuario.query.filter_by(usuario="admin").first():
            password_plano = "admin123"  # CÁMBIALO LUEGO
            password_hash = bcrypt.generate_password_hash(password_plano).decode("utf-8")
            admin = Usuario(
                usuario="admin",
                password_hash=password_hash,
                rol="admin",
                area_id=None,  # Admin sin área específica
            )
            db.session.add(admin)

        db.session.commit()
        print("Base de datos inicializada. Usuario admin / admin123")


# =========================
# Rutas de autenticación
# =========================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        password = request.form.get("password", "")

        if not usuario or not password:
            flash("Usuario y contraseña son obligatorios", "danger")
            return redirect(url_for("login"))

        user = Usuario.query.filter_by(usuario=usuario).first()
        if not user:
            flash("Usuario o contraseña incorrectos", "danger")
            return redirect(url_for("login"))

        if not bcrypt.check_password_hash(user.password_hash, password):
            flash("Usuario o contraseña incorrectos", "danger")
            return redirect(url_for("login"))

        # Login OK
        session["user_id"] = user.id
        session["usuario"] = user.usuario
        session["rol"] = user.rol

        flash(f"Bienvenido, {user.usuario}", "success")
        return redirect(url_for("inventario"))

    # GET
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada", "info")
    return redirect(url_for("login"))


# =========================
# Ruta principal
# =========================

@app.route("/")
@login_required
def index():
    # Redirigimos al inventario por defecto
    return redirect(url_for("inventario"))


# =========================
# Escaneo por área
# =========================

@app.route("/scan/<codigo_area>", methods=["GET", "POST"])
@login_required
def scan_area(codigo_area):
    area = Area.query.filter_by(codigo=codigo_area).first_or_404()

    if request.method == "POST":
        linea = request.form.get("scan_data", "").strip()

        if not linea:
            flash("No se recibió ningún dato del escáner", "warning")
            return redirect(request.url)

        try:
            datos = parse_linea_inventario(linea)
        except ValueError as e:
            flash(f"Error al interpretar el código: {e}", "danger")
            return redirect(request.url)

        # Buscar / crear producto
        prod = Producto.query.filter_by(
            codigo_normalizado=datos["codigo_normalizado"]
        ).first()

        if not prod:
            prod = Producto(
                codigo_raw=datos["codigo_raw"],
                codigo_normalizado=datos["codigo_normalizado"],
                descripcion=datos["descripcion"],
                pais=datos["pais"],
                volumen_texto=datos["volumen_texto"],
                activo=True,
            )
            db.session.add(prod)
            db.session.flush()  # Para que tenga ID

        # Crear lote
        lote = Lote(
            producto=prod,
            lote=datos["lote"],
            fecha_vencimiento=datos["fecha_vencimiento"],
            area=area,
            cantidad=1,
        )
        db.session.add(lote)
        db.session.commit()

        flash(
            f"Registrado {prod.codigo_normalizado} (lote {lote.lote}) en {area.nombre}",
            "success",
        )
        # Recargar para que el input quede listo para el siguiente escaneo
        return redirect(request.url)

    # GET
    return render_template("scan_area.html", area=area)


# =========================
# Vista de inventario
# =========================

@app.route("/inventario")
@login_required
def inventario():
    # Se puede filtrar por área si quieres
    area_codigo = request.args.get("area")
    query = Lote.query.join(Producto).join(Area)
    hoy = date.today()
    limite_alerta = hoy + timedelta(days=90)

    if area_codigo:
        query = query.filter(Area.codigo == area_codigo)

    lotes = query.order_by(Producto.codigo_normalizado.asc()).all()
    areas = Area.query.order_by(Area.nombre.asc()).all()

    hoy = date.today()
    limite_alerta = hoy + timedelta(days=90)  # <-- NUEVO: calculamos el límite en Python

    return render_template(
        "inventario.html",
        lotes=lotes,
        areas=areas,
        area_codigo_seleccionada=area_codigo,
        hoy=hoy,
        limite_alerta=limite_alerta,          # <-- NUEVO: lo mandamos al template
    )


# =========================
# Alertas de vencimiento
# =========================

@app.route("/alertas")
@login_required
def alertas():
    hoy = date.today()
    dias_alerta = 90
    limite = hoy + timedelta(days=dias_alerta)

    vencidos = (
        Lote.query
        .filter(
            Lote.fecha_vencimiento != None,
            Lote.fecha_vencimiento < hoy
        )
        .order_by(Lote.fecha_vencimiento.asc())
        .all()
    )

    proximos = (
        Lote.query
        .filter(
            Lote.fecha_vencimiento != None,
            Lote.fecha_vencimiento >= hoy,
            Lote.fecha_vencimiento <= limite
        )
        .order_by(Lote.fecha_vencimiento.asc())
        .all()
    )

    return render_template(
        "alertas.html",
        vencidos=vencidos,
        proximos=proximos,
        hoy=hoy,
        dias_alerta=dias_alerta,
    )


# =========================
# Pequeña utilidad: contexto
# =========================

@app.context_processor
def inject_globals():
    """Variables disponibles en todos los templates."""
    usuario = session.get("usuario")
    rol = session.get("rol")
    areas = Area.query.order_by(Area.nombre.asc()).all() if "user_id" in session else []
    return dict(
        usuario_actual=usuario,
        rol_actual=rol,
        areas_nav=areas,
    )


# =========================
# Solo si ejecutas python app.py
# =========================

if __name__ == "__main__":
    # Modo desarrollo local
    app.run(debug=True)

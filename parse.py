import re
from datetime import date
from typing import Dict, Any


def parse_fecha_vencimiento(fecha_raw: str):
    """
    Convierte '10-2029' o '10/2029' a date(2029, 10, 31).
    Si no puede, devuelve None.
    """
    if not fecha_raw:
        return None

    s = fecha_raw.strip()
    m = re.match(r"^(\d{2})[-/](\d{4})$", s)
    if not m:
        return None

    mes = int(m.group(1))
    anio = int(m.group(2))

    # último día del mes (sencillo)
    if mes == 2:
        dia = 28
    elif mes in (1, 3, 5, 7, 8, 10, 12):
        dia = 31
    else:
        dia = 30

    return date(anio, mes, dia)


def _format_codigo(raw: str) -> str:
    """
    Formatea código tipo "HI4015'01" -> "HI 4015-01"
    usando tu lógica, y en mayúsculas.
    """
    if not raw:
        return ""
    s = raw.upper().strip()
    # letras + numeros + separador raro opcional + sufijo numérico opcional
    m = re.match(r"^([A-Z]+)(\d+)(?:[^\d]+)?(\d+)?$", s)
    if m:
        letters, mainnum, suffix = m.groups()
        res = f"{letters} {mainnum}"
        if suffix:
            res += f"-{suffix}"
        return res
    # fallback: quitar cosas raras manteniendo guion
    t = re.sub(r"[^A-Z0-9\-]", "", s)
    t = re.sub(r"^([A-Z]+)(\d+)", r"\1 \2", t)
    return t


def parse_linea_inventario(linea: str) -> Dict[str, Any]:
    """
    Parsea una línea del escáner y devuelve un diccionario con:
      - codigo_raw
      - codigo_normalizado  (ej: "HI 4015-01")
      - lote
      - pais
      - fecha_vencimiento   (date o None)
      - descripcion         (descripcion + volumen si existe)
      - volumen_texto       (ej: "Vol. 500 mL")

    Ejemplo de entrada:
      "HI4015'01Ñ0742ÑROMANIAÑ10-2029Ñ0.1M SILVER STANDARD ' VOL. 500 ML."
    """
    if linea is None:
        linea = ""
    s = linea.strip()

    # 1) separar por Ñ (principal)
    parts = s.split("Ñ")
    # fallback: otros separadores si no hubiera Ñ
    if len(parts) < 2:
        parts = re.split(r"[|\t;]", s)

    # -------- campos básicos --------
    codigo_raw = parts[0].strip() if len(parts) >= 1 else ""
    codigo_normalizado = _format_codigo(codigo_raw)

    lote = parts[1].strip() if len(parts) >= 2 else ""
    pais = parts[2].strip() if len(parts) >= 3 else ""
    fecha_raw = parts[3].strip() if len(parts) >= 4 else ""

    # aquí convertimos a date para poder usar alertas de vencimiento
    fecha_vencimiento = parse_fecha_vencimiento(fecha_raw)

    # -------- descripción y volumen --------
    desc_raw = ""
    if len(parts) >= 5:
        # por si vienen más Ñ al final
        desc_raw = "Ñ".join(p.strip() for p in parts[4:])
    desc_raw = desc_raw.replace("'", "").strip()

    descripcion = desc_raw
    volumen_texto = ""

    # 1º intento: buscar "VOL. 500 ML", "Vol 500 mL", etc.
    mvol = re.search(r"(VOL\.?\s*[\d.,]+\s*(?:ML|L|M)?\.?)", " " + desc_raw, flags=re.I)
    if mvol:
        volumen_texto = mvol.group(1).strip()
        # quitar ese trozo de la descripción
        descripcion = re.sub(re.escape(mvol.group(1)), "", desc_raw, flags=re.I).strip()
    else:
        # 2º intento: algo tipo "500 mL", "0.1M", etc. al final
        m2 = re.search(r"((?:\d+[.,]?\d*)\s*(?:ML|L|M)\.?)\s*$", desc_raw, flags=re.I)
        if m2:
            volumen_texto = m2.group(1).strip()
            descripcion = desc_raw[: m2.start()].strip()

    # limpiar espacios extra y puntos
    descripcion = re.sub(r"\s+", " ", descripcion).strip(" .")
    volumen_texto = volumen_texto.strip()

    # descripción + volumen (lo que te interesa ver normalmente)
    descripcion_con_volumen = descripcion
    if volumen_texto:
        descripcion_con_volumen = f"{descripcion} - {volumen_texto}"

    # -------- resultado --------
    return {
        "codigo_raw": codigo_raw,
        "codigo_normalizado": codigo_normalizado,
        "lote": lote,
        "pais": pais,
        "fecha_vencimiento": fecha_vencimiento,
        "descripcion": descripcion_con_volumen,
        "volumen_texto": volumen_texto,
    }


# Prueba rápida local (opcional)
if __name__ == "__main__":
    linea = "HI84532'55Ñ9864ÑROMANIAÑ02-2029ÑTITRATABLE ACIDITY CALIBRATION STANDARD ' Vol. 230 mL."
    datos = parse_linea_inventario(linea)
    print(datos["codigo_normalizado"], "|", datos["descripcion"], "|", datos["fecha_vencimiento"])

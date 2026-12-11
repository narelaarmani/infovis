"""Arma los CSV de los gráficos de Netflix Wrapped 2026.

Lee el export de Netflix (tp1/data, que NO se sube al repo) y escribe en
netflix-wrapped/data/ solo tablas limpias, sin IPs ni datos de la cuenta.

Uso, desde la raíz del repo:
    python3 netflix-wrapped/preparar_datos.py
"""
import csv
import os
from collections import defaultdict
from datetime import date, datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRADA = os.path.join(RAIZ, "tp1", "data", "CONTENT_INTERACTION", "ViewingActivity.csv")
SALIDA = os.path.join(RAIZ, "netflix-wrapped", "data")
GENEROS = os.path.join(SALIDA, "generos.csv")   # lo edito a mano: un género por título

PERFIL = "NARELA"
ANIO = 2026
MINIMO_SEGUNDOS = 120          # menos de 2 minutos no cuenta como "ver"
HORAS_UTC_A_ARG = -3           # Netflix guarda la hora en UTC
EPISODIOS_MARATON = 3          # 3 o más capítulos de la misma serie el mismo día
MINIMO_CAPITULOS_GANTT = 5     # el Gantt muestra solo series de 5 capítulos o más

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]

# Series cuyo nombre tiene ":" adentro (si no, se cortarían en el primer ":")
SERIES_CON_DOS_PUNTOS = [
    "Love Is Blind: Argentina",
    "Reality Check: Inside America's Next Top Model",
    "TURN: Washington's Spies",
]
# Títulos con ":" que son películas, no capítulos
PELICULAS_CON_DOS_PUNTOS = [
    "The Lord of the Rings: The Fellowship of the Ring",
    "Emi Martínez: The Kid Who Stops Time",
]


def segundos(duracion):
    h, m, s = map(int, duracion.split(":"))
    return h * 3600 + m * 60 + s


def serie_y_tipo(titulo):
    for peli in PELICULAS_CON_DOS_PUNTOS:
        if titulo.startswith(peli):
            return peli, "Película"
    for serie in SERIES_CON_DOS_PUNTOS:
        if titulo.startswith(serie + ":"):
            return serie, "Serie"
    if ":" in titulo:
        return titulo.split(":")[0].strip(), "Serie"
    return titulo, "Película"


def pantalla(dispositivo):
    if "TV" in dispositivo:
        return "TV"
    if "iPhone" in dispositivo:
        return "iPhone"
    if "iPad" in dispositivo:
        return "iPad"
    return "Compu"


def horas(seg):
    return round(seg / 3600, 1)


def escribir(nombre, encabezado, filas):
    with open(os.path.join(SALIDA, nombre), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(encabezado)
        w.writerows(filas)
    print(f"  {nombre}: {len(filas)} filas")


def leer_generos():
    with open(GENEROS, encoding="utf-8") as f:
        return {fila["titulo"]: fila["genero"] for fila in csv.DictReader(f)}


def leer_vistas(generos):
    vistas = []
    with open(ENTRADA, encoding="utf-8-sig") as f:
        for fila in csv.DictReader(f):
            if fila["Profile Name"] != PERFIL:
                continue
            if fila["Supplemental Video Type"]:          # trailers, hooks, recaps
                continue
            seg = segundos(fila["Duration"])
            if seg < MINIMO_SEGUNDOS:
                continue
            inicio = datetime.strptime(fila["Start Time"], "%Y-%m-%d %H:%M:%S")
            inicio += timedelta(hours=HORAS_UTC_A_ARG)
            if inicio.year != ANIO:
                continue
            serie, tipo = serie_y_tipo(fila["Title"])
            vistas.append({
                "inicio": inicio,
                "titulo": fila["Title"],
                "serie": serie,
                "tipo": tipo,
                "genero": generos.get(serie, "Sin género"),
                "pantalla": pantalla(fila["Device Type"]),
                "segundos": seg,
                "autoplay": "Sí" if "Autoplayed" in fila["Attributes"] else "No",
            })
    vistas.sort(key=lambda v: v["inicio"])
    return vistas


def limpio(vistas):
    filas = [[
        v["inicio"].strftime("%Y-%m-%d"), v["inicio"].strftime("%H:%M"),
        DIAS[v["inicio"].weekday()], v["inicio"].hour, MESES[v["inicio"].month - 1],
        v["titulo"], v["serie"], v["tipo"], v["genero"], v["pantalla"],
        round(v["segundos"] / 60, 1), round(v["segundos"] / 3600, 2), v["autoplay"],
    ] for v in vistas]
    escribir("netflix-2026-limpio.csv",
             ["fecha", "hora_inicio", "dia", "hora", "mes", "titulo", "serie",
              "tipo", "genero", "pantalla", "minutos", "horas", "autoplay"], filas)


def flourish_generos_acumulado(vistas):
    """Bar chart race: una fila por género, una columna por semana (horas acumuladas).
    Incluye series y películas."""
    primer_domingo = date(ANIO, 1, 1) + timedelta(days=(6 - date(ANIO, 1, 1).weekday()))
    ultimo = vistas[-1]["inicio"].date()
    semanas = []
    d = primer_domingo
    while True:
        semanas.append(d)
        if d >= ultimo:
            break
        d += timedelta(days=7)

    por_genero = defaultdict(lambda: defaultdict(int))
    for v in vistas:
        dia = v["inicio"].date()
        fin_semana = next(s for s in semanas if s >= dia)
        por_genero[v["genero"]][fin_semana] += v["segundos"]

    filas = []
    for genero, sem in por_genero.items():
        acumulado, fila = 0, [genero]
        for s in semanas:
            acumulado += sem.get(s, 0)
            fila.append(horas(acumulado))
        filas.append(fila)
    filas.sort(key=lambda f: -f[-1])
    escribir("flourish-generos-acumulado.csv",
             ["Género"] + [s.isoformat() for s in semanas], filas)


def datawrapper_hora_dia(vistas):
    """Tabla con mapa de calor: una fila por hora, una columna por día (horas vistas)."""
    t = defaultdict(int)
    for v in vistas:
        t[(v["inicio"].hour, v["inicio"].weekday())] += v["segundos"]
    filas = [[f"{h:02d} h"] + [horas(t[(h, d)]) for d in range(7)] for h in range(24)]
    escribir("datawrapper-hora-dia.csv", ["Hora"] + DIAS, filas)


def rawgraphs_gantt_series(vistas):
    """Gantt: una barra por serie, del primer al último día que la vi.
    'fin' es el día siguiente al último, para que una serie vista en un solo día
    tenga una barra de un día de ancho y no de cero."""
    por_serie = defaultdict(list)
    for v in vistas:
        if v["tipo"] == "Serie":
            por_serie[v["serie"]].append(v)
    filas = []
    for serie, vs in por_serie.items():
        capitulos = len({v["titulo"] for v in vs})
        if capitulos < MINIMO_CAPITULOS_GANTT:
            continue
        dias = sorted({v["inicio"].date() for v in vs})
        en_curso = (dias[-1] - dias[0]).days + 1
        # Normalizo por capítulo: una serie larga tarda más aunque la mire al mismo ritmo
        filas.append([serie, dias[0].isoformat(), (dias[-1] + timedelta(days=1)).isoformat(),
                      vs[0]["genero"], capitulos, len(dias), en_curso,
                      horas(sum(v["segundos"] for v in vs)),
                      round(capitulos / en_curso, 1),      # ritmo de punta a punta
                      round(capitulos / len(dias), 1),     # ritmo los días que la miré
                      "Maratón" if capitulos / en_curso >= EPISODIOS_MARATON else "De a poco"])
    filas.sort(key=lambda f: f[1])
    escribir("rawgraphs-gantt-series.csv",
             ["serie", "inicio", "fin", "genero", "capitulos", "dias_que_la_vi",
              "dias_en_curso", "horas", "capitulos_por_dia", "capitulos_por_dia_visto", "ritmo"], filas)


def tableau_maratones(vistas):
    """Una fila por día y serie: cuántos capítulos distintos vi y si fue maratón."""
    capitulos = defaultdict(set)
    seg = defaultdict(int)
    genero = {}
    for v in vistas:
        if v["tipo"] != "Serie":
            continue
        clave = (v["inicio"].date(), v["serie"])
        capitulos[clave].add(v["titulo"])
        genero[v["serie"]] = v["genero"]
        seg[clave] += v["segundos"]
    filas = []
    for (dia, serie) in sorted(capitulos):
        n = len(capitulos[(dia, serie)])
        filas.append([dia.isoformat(), DIAS[dia.weekday()], MESES[dia.month - 1], serie,
                      genero[serie], n, horas(seg[(dia, serie)]), "Sí" if n >= EPISODIOS_MARATON else "No"])
    escribir("tableau-maratones.csv",
             ["fecha", "dia", "mes", "serie", "genero", "capitulos", "horas", "maraton"], filas)


def resumen(vistas):
    total = sum(v["segundos"] for v in vistas)
    def top(clave, filtro=lambda v: True):
        t = defaultdict(int)
        for v in vistas:
            if filtro(v):
                t[clave(v)] += v["segundos"]
        k = max(t, key=t.get)
        return k, horas(t[k])
    series = {v["serie"] for v in vistas if v["tipo"] == "Serie"}
    pelis = {v["serie"] for v in vistas if v["tipo"] == "Película"}
    tv = sum(v["segundos"] for v in vistas if v["pantalla"] == "TV")
    print("\nResumen 2026 (para la portada):")
    print(f"  vistas: {len(vistas)} · horas: {horas(total)}")
    print(f"  series distintas: {len(series)} · películas distintas: {len(pelis)}")
    print(f"  serie del año: {top(lambda v: v['serie'], lambda v: v['tipo'] == 'Serie')}")
    print(f"  día: {top(lambda v: DIAS[v['inicio'].weekday()])}")
    print(f"  hora: {top(lambda v: v['inicio'].hour)}")
    print(f"  mes: {top(lambda v: MESES[v['inicio'].month - 1])}")
    print(f"  en la TV: {round(100 * tv / total)} %")
    print(f"  género del año: {top(lambda v: v['genero'])}")


if __name__ == "__main__":
    os.makedirs(SALIDA, exist_ok=True)
    vistas = leer_vistas(leer_generos())
    sin_genero = sorted({v["serie"] for v in vistas if v["genero"] == "Sin género"})
    if sin_genero:
        print("OJO, títulos sin género en generos.csv:", ", ".join(sin_genero))
    print(f"Escribiendo en {SALIDA}:")
    limpio(vistas)
    flourish_generos_acumulado(vistas)
    datawrapper_hora_dia(vistas)
    rawgraphs_gantt_series(vistas)
    tableau_maratones(vistas)
    resumen(vistas)

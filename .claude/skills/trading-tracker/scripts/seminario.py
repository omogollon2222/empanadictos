#!/usr/bin/env python3
"""Estrategias del Seminario Creando Riqueza sobre SPY (velas de 1 hora).

  python3 seminario.py descargar        # velas 1h de SPY (Yahoo, 730 dias) -> datos/SPY_1h*.csv
Herramienta educativa. No crea ordenes en ningun broker.
"""
import csv, json, math, os, sys, urllib.request
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(BASE, "datos")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch(ticker, interval, rango, prepost):
    last = None
    for host in ("query1", "query2"):
        try:
            d = _get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{ticker}?range={rango}"
                     f"&interval={interval}&includePrePost={'true' if prepost else 'false'}")
            break
        except Exception as e:  # noqa: BLE001
            last = e
    else:
        raise last
    res = d["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    out = []
    for i, ts in enumerate(res.get("timestamp", [])):
        vals = [q[k][i] for k in ("open", "high", "low", "close")]
        if None in vals:
            continue
        local = datetime.fromtimestamp(ts, timezone.utc).astimezone(NY)
        out.append([local.strftime("%Y-%m-%d %H:%M"), *vals, q["volume"][i] or 0])
    return out


def cmd_descargar():
    os.makedirs(DATOS, exist_ok=True)
    for name, prepost in (("SPY_1h.csv", False), ("SPY_1h_ext.csv", True)):
        rows = fetch("SPY", "1h", "730d", prepost)
        with open(os.path.join(DATOS, name), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["DatetimeNY", "Open", "High", "Low", "Close", "Volume"])
            w.writerows(rows)
        print(name, len(rows), rows[0][0] if rows else "-", "->", rows[-1][0] if rows else "-")
    rows = fetch("SPY", "1d", "5y", False)
    with open(os.path.join(DATOS, "SPY_1d.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Open", "High", "Low", "Close", "Volume"])
        w.writerows([[r[0][:10], *r[1:]] for r in rows])
    print("SPY_1d.csv", len(rows))


# ------------------------------------------------------------------ datos
def load_1h():
    out = {}
    with open(os.path.join(DATOS, "SPY_1h.csv")) as f:
        for r in csv.DictReader(f):
            d, t = r["DatetimeNY"].split(" ")
            if t == "16:00":          # barra de cierre sin volumen
                continue
            ini = datetime.strptime(r["DatetimeNY"], "%Y-%m-%d %H:%M").replace(tzinfo=NY)
            fin = min(ini + timedelta(hours=1), ini.replace(hour=16, minute=0))
            if fin > datetime.now(NY):   # vela aun abierta: nunca se usa
                continue
            out.setdefault(d, []).append({"t": t, "o": float(r["Open"]), "h": float(r["High"]),
                                          "l": float(r["Low"]), "c": float(r["Close"])})
    return out


def load_1d():
    with open(os.path.join(DATOS, "SPY_1d.csv")) as f:
        return [{"d": r["Date"], "o": float(r["Open"]), "h": float(r["High"]), "l": float(r["Low"]),
                 "c": float(r["Close"])} for r in csv.DictReader(f)]


def completar_diario(daily, dias):
    """Agrega al diario las sesiones completas que faltan, armadas con sus velas de 1 hora."""
    hay = {x["d"] for x in daily}
    for f, v in dias.items():
        if f not in hay and len(v) >= 7:
            daily.append({"d": f, "o": v[0]["o"], "h": max(x["h"] for x in v), "l": min(x["l"] for x in v),
                          "c": v[-1]["c"]})
    daily.sort(key=lambda x: x["d"])
    return daily


def sma(vals, n):
    return sum(vals[-n:]) / n if len(vals) >= n else None


def rsi(closes, n=14):
    if len(closes) <= n:
        return None
    g = l = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        g += max(d, 0); l += max(-d, 0)
    g /= n; l /= n
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        g = (g * (n - 1) + max(d, 0)) / n; l = (l * (n - 1) + max(-d, 0)) / n
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)


GAP = 0.003      # 0,3 % para llamar gap al alza / a la baja
CARA = 0.01      # a menos de 1 % del maximo de 20 dias = zona cara


def contexto(daily, fecha, open_hoy):
    """Contexto con el grafico diario hasta el cierre ANTERIOR a 'fecha'."""
    prev = [x for x in daily if x["d"] < fecha]
    if len(prev) < 41:
        return None
    cl = [x["c"] for x in prev]
    c = cl[-1]
    m = {k: sma(cl, k) for k in (20, 40, 100, 200)}
    if c > m[20] > m[40]:
        tend = "alcista"
    elif c < m[20] < m[40]:
        tend = "bajista"
    else:
        tend = "lateral"
    techo20 = max(x["h"] for x in prev[-20:])
    r = rsi(cl[-120:])
    cara = c >= techo20 * (1 - CARA) or (r is not None and r > 70)
    g = open_hoy / c - 1
    gap = "al alza" if g > GAP else "a la baja" if g < -GAP else "normal"
    return {"cierre_prev": c, "max_prev": prev[-1]["h"], "min_prev": prev[-1]["l"], "tendencia": tend,
            "zona_cara": cara, "rsi": r, "techo20": techo20, "piso20": min(x["l"] for x in prev[-20:]),
            "gap": gap, "gap_pct": g * 100, **{f"sma{k}": v for k, v in m.items()}}


def es_roja(v): return v["c"] < v["o"]
def es_verde(v): return v["c"] > v["o"]


def pivots(bars, kind):
    out = []
    for i in range(1, len(bars) - 1):
        if kind == "h" and bars[i]["h"] >= bars[i - 1]["h"] and bars[i]["h"] >= bars[i + 1]["h"]:
            out.append((i, bars[i]["h"]))
        if kind == "l" and bars[i]["l"] <= bars[i - 1]["l"] and bars[i]["l"] <= bars[i + 1]["l"]:
            out.append((i, bars[i]["l"]))
    return out


def techo_canal(hist):
    """Techo descendente de las ultimas ~3 sesiones (hist = velas 1h previas).
    Devuelve (valor proyectado en la siguiente vela, toques, pisos_mas_altos) o None."""
    w = hist[-21:]
    ph = pivots(w, "h")
    if len(ph) < 2:
        return None
    (i1, h1) = max(ph, key=lambda p: p[1])
    later = [p for p in ph if p[0] >= i1 + 3 and p[1] < h1]
    if not later:
        return None
    (i2, h2) = max(later, key=lambda p: p[1])
    pend = (h2 - h1) / (i2 - i1)
    linea = lambda i: h1 + pend * (i - i1)
    toques = sum(1 for i, h in ph if abs(h - linea(i)) / linea(i) < 0.0015)
    if any(w[i]["c"] > linea(i) * 1.001 for i in range(i1, len(w))):   # ya lo rompio antes
        return None
    pl = [p for p in pivots(w, "l") if p[0] >= i1]
    pisos_altos = len(pl) >= 2 and pl[-1][1] > pl[-2][1]
    return linea(len(w)), max(toques, 2), pisos_altos


def evaluar_dia(daily, dias, fecha, piso_gap="cierre"):
    """Señales de las estrategias 1, 2, 4 y 6 para 'fecha'. Solo usa velas cerradas."""
    velas = dias[fecha]
    if not velas or velas[0]["t"] != "09:30":
        return None
    ctx = contexto(daily, fecha, velas[0]["o"])
    if not ctx:
        return None
    fechas = sorted(dias)
    k = fechas.index(fecha)
    hist = [v for f in fechas[max(0, k - 3):k] for v in dias[f]]
    res = {}
    v1 = velas[0]
    # E1 Primera vela roja (PUT, vela 9:30-10:30)
    cond = ctx["tendencia"] == "alcista" or ctx["zona_cara"]
    if not cond:
        res[1] = {"senal": False, "motivo": "no viene de tendencia alcista ni de zona cara"}
    elif not es_roja(v1):
        res[1] = {"senal": False, "motivo": "la vela de las 10 cerró verde"}
    else:
        res[1] = {"senal": True, "tipo": "PUT", "vela": 0, "motivo": "contexto alcista/caro y vela de las 10 roja"}
    # E2 Ruptura del piso del gap (PUT, desde la vela 10:30-11:30)
    if ctx["gap"] != "al alza":
        res[2] = {"senal": False, "motivo": f"sin gap al alza (gap {ctx['gap']})"}
    else:
        piso = v1["l"] if piso_gap == "vela1" else ctx["cierre_prev"]
        res[2] = {"senal": False, "motivo": f"ninguna vela roja cerró bajo el piso del gap ({piso:.2f})", "piso": piso}
        for j in range(1, len(velas)):
            v = velas[j]
            if es_roja(v) and v["c"] < piso:
                res[2] = {"senal": True, "tipo": "PUT", "vela": j, "piso": piso,
                          "motivo": f"vela {v['t']} roja cerró bajo el piso del gap {piso:.2f}"}
                break
            if v["l"] < piso and v["c"] >= piso:
                res[2]["motivo"] = f"solo la mecha cruzó el piso ({v['t']}); no cuenta"
    # E4 Gap normal al alza (CALL, vela 10:30-11:30)
    if len(velas) < 2:
        res[4] = {"senal": False, "motivo": "la vela de las 11 aún no cierra"}
    else:
        v2 = velas[1]
        techo_lat = max(ctx["max_prev"], v1["h"])
        escalera = len(hist) >= 2 and all(es_verde(x) for x in (hist[-1], v1)) and v1["c"] > hist[-1]["c"] > hist[-2]["c"]
        if ctx["gap"] == "a la baja":
            res[4] = {"senal": False, "motivo": "gap a la baja"}
        elif ctx["tendencia"] != "lateral":
            res[4] = {"senal": False, "motivo": f"no es zona lateral (tendencia {ctx['tendencia']})"}
        elif not (es_verde(v2) and v2["c"] > techo_lat):
            res[4] = {"senal": False, "motivo": f"la vela de las 11 no cerró verde sobre el lateral ({techo_lat:.2f})"}
        elif escalera:
            res[4] = {"senal": False, "motivo": "última vela de una escalera: entrada tardía"}
        else:
            res[4] = {"senal": True, "tipo": "CALL", "vela": 1, "motivo": f"vela de las 11 verde cerró sobre el lateral {techo_lat:.2f}"}
    # E6 Ruptura del techo del canal bajista (CALL, vela de las 11 o la de 15:30-16:00)
    res[6] = {"senal": False, "motivo": "no hay canal bajista con 2 toques al techo"}
    for j in (1, len(velas) - 1):
        if j >= len(velas) or j < 1:
            continue
        tc = techo_canal(hist + velas[:j])
        if not tc:
            continue
        linea, toques, altos = tc
        if not altos:
            res[6] = {"senal": False, "motivo": "el canal no hace pisos más altos"}
            continue
        v = velas[j]
        if es_verde(v) and v["c"] > linea:
            res[6] = {"senal": True, "tipo": "CALL", "vela": j, "techo": linea,
                      "motivo": f"vela {v['t']} verde cerró sobre el techo del canal ({linea:.2f}, {toques} toques)"}
            break
        res[6] = {"senal": False, "motivo": f"canal bajista con techo en {linea:.2f}; ninguna vela verde lo rompió"}
    return {"fecha": fecha, "ctx": ctx, "res": res}


def resultado(velas, j, tipo):
    """Cuánto se movió SPY a favor desde el cierre de la vela de entrada hasta el cierre del día."""
    e = velas[j]["c"]
    resto = velas[j + 1:]
    fin = velas[-1]["c"]
    s = 1 if tipo == "CALL" else -1
    mov = s * (fin / e - 1) * 100
    if resto:
        mfe = max(s * ((x["h"] if s > 0 else x["l"]) / e - 1) * 100 for x in resto)
        mae = min(s * ((x["l"] if s > 0 else x["h"]) / e - 1) * 100 for x in resto)
    else:
        mfe = mae = 0.0
    return {"entrada": e, "cierre": fin, "mov": mov, "mfe": mfe, "mae": mae, "acierto": mov > 0}


NOMBRES = {1: "Primera vela roja", 2: "Ruptura del piso del gap", 4: "Gap normal al alza",
           6: "Ruptura del techo del canal bajista"}
TIPOS = {1: "PUT", 2: "PUT", 4: "CALL", 6: "CALL"}


def cmd_backtest(piso_gap="cierre", quiet=False):
    dias = load_1h()
    daily = completar_diario(load_1d(), dias)
    fechas = [f for f in sorted(dias) if len(dias[f]) >= 7]   # dias completos
    ops = {k: [] for k in NOMBRES}
    base = {k: [] for k in NOMBRES}
    for f in fechas:
        ev = evaluar_dia(daily, dias, f, piso_gap)
        if not ev:
            continue
        for k, r in ev["res"].items():
            j_base = 0 if k == 1 else 1
            if j_base < len(dias[f]) - 1:
                base[k].append(resultado(dias[f], j_base, TIPOS[k])["acierto"])
            if r["senal"] and r["vela"] < len(dias[f]) - 1:
                o = resultado(dias[f], r["vela"], r["tipo"])
                o.update(fecha=f, hora=dias[f][r["vela"]]["t"])
                ops[k].append(o)
    stats = []
    for k in NOMBRES:
        o = ops[k]
        n = len(o)
        st = {"estrategia": k, "nombre": NOMBRES[k], "tipo": TIPOS[k], "dias": len(fechas), "senales": n,
              "aciertos_pct": round(sum(x["acierto"] for x in o) / n * 100, 1) if n else None,
              "mov_prom_pct": round(sum(x["mov"] for x in o) / n, 3) if n else None,
              "mfe_prom_pct": round(sum(x["mfe"] for x in o) / n, 3) if n else None,
              "mae_prom_pct": round(sum(x["mae"] for x in o) / n, 3) if n else None,
              "base_aciertos_pct": round(sum(base[k]) / len(base[k]) * 100, 1) if base[k] else None,
              "desde": fechas[0], "hasta": fechas[-1]}
        stats.append(st)
        if not quiet:
            print(f"E{k} {NOMBRES[k]:<38} {TIPOS[k]:4} señales {n:3}  aciertos {st['aciertos_pct']}%  "
                  f"mov {st['mov_prom_pct']}%  MFE {st['mfe_prom_pct']}%  MAE {st['mae_prom_pct']}%  | base {st['base_aciertos_pct']}%")
    return stats, ops


# ------------------------------------------------------------ calculadora $100
from statistics import NormalDist as _ND
_N = _ND().cdf
IV_SIM, COMISION, HORAS_ANO, MONTO = 0.15, 0.65, 252 * 6.5, 100.0


def _bs(S, K, T, tipo, sig=IV_SIM, r=0.04):
    """Precio teórico (Black-Scholes) de una opción europea."""
    if T <= 0:
        return max(S - K, 0) if tipo == "CALL" else max(K - S, 0)
    d1 = (math.log(S / K) + (r + sig * sig / 2) * T) / (sig * math.sqrt(T))
    d2 = d1 - sig * math.sqrt(T)
    c = S * _N(d1) - K * math.exp(-r * T) * _N(d2)
    return c if tipo == "CALL" else c - S + K * math.exp(-r * T)


def _strike_100(S, T, tipo):
    """Strike más cercano al precio cuya prima entra en $100 (1 contrato)."""
    K, paso = round(S), (1 if tipo == "CALL" else -1)
    while _bs(S, K, T, tipo) * 100 > MONTO:
        K += paso
    return K


def simular_100(o, tipo):
    """Pone $100 en una señal: opción que vence al cierre del día siguiente vs $100 en acciones."""
    S0, S1 = o["entrada"], o["cierre"]
    h, m = map(int, o["hora"].split(":"))
    T0 = (max(16 - (h + m / 60 + 1), 0) + 6.5) / HORAS_ANO
    T1 = 6.5 / HORAS_ANO
    K = _strike_100(S0, T0, tipo)
    p0, p1 = _bs(S0, K, T0, tipo), _bs(S1, K, T1, tipo)
    signo = 1 if tipo == "CALL" else -1
    return {"opcion": 100 * (p1 - p0) - 2 * COMISION, "acciones": MONTO * signo * (S1 / S0 - 1)}


def tabla_sim100(ops):
    out = []
    for k in NOMBRES:
        r = [simular_100(o, TIPOS[k]) for o in ops[k]]
        n = len(r)
        if not n:
            continue
        opc = [x["opcion"] for x in r]
        mejor = max(opc)
        out.append({"estrategia": k, "nombre": NOMBRES[k], "tipo": TIPOS[k], "operaciones": n,
                    "opcion_total": round(sum(opc), 2), "opcion_prom": round(sum(opc) / n, 2),
                    "opcion_ganadas": sum(1 for x in opc if x > 0), "opcion_mejor": round(mejor, 2),
                    "opcion_sin_mejor": round(sum(opc) - mejor, 2),
                    "acciones_total": round(sum(x["acciones"] for x in r), 2),
                    "acciones_ganadas": sum(1 for x in r if x["acciones"] > 0)})
    return out


def tabla_escenario(precio):
    """Si entras hoy al último precio con $100: resultado al cierre de mañana según cuánto se mueva SPY."""
    T0 = 6.5 / HORAS_ANO
    out = []
    for tipo in ("CALL", "PUT"):
        K = _strike_100(precio, T0, tipo)
        prima = _bs(precio, K, T0, tipo)
        be = K + prima if tipo == "CALL" else K - prima
        for mv in (-1.0, -0.5, -0.25, 0.0, 0.25, 0.5, 1.0):
            S1 = precio * (1 + mv / 100)
            out.append({"id": f"{tipo}{mv:+.2f}", "tipo": tipo, "mov_pct": mv, "spy": round(S1, 2),
                        "strike": K, "prima": round(prima * 100, 2), "equilibrio": round(be, 2),
                        "opcion": round(100 * (_bs(S1, K, 0, tipo) - prima) - 2 * COMISION, 2),
                        "acciones": round(MONTO * (mv / 100) * (1 if tipo == "CALL" else -1), 2)})
    return out


# ------------------------------------------------------- evaluación al cierre
LOG_CIERRE = os.path.join(BASE, "simulacion", "opciones_100.json")


def _valor(S, K, tipo, horas):
    return _bs(S, K, horas / HORAS_ANO, tipo)


def cmd_cierre(fecha=None):
    """Evalúa al cierre, con $100 simulados en opciones de SPY que vencen al cierre del día siguiente:
    a) las señales de hoy (entrada al cierre de la vela de la señal);
    b) la entrada hipotética del aviso de las 3:35 (CALL y PUT al cierre de la vela 14:30-15:30);
    c) cierra a su vencimiento las entradas abiertas de días anteriores."""
    dias = load_1h()
    daily = completar_diario(load_1d(), dias)
    fechas = sorted(f for f in dias if dias[f])
    hoy = fecha or fechas[-1]
    v = dias.get(hoy, [])
    if len(v) < 7:
        print(f"{hoy}: la sesión aún no tiene las 7 velas cerradas; no se evalúa.")
        return
    cierre = v[-1]["c"]
    log = json.load(open(LOG_CIERRE)) if os.path.exists(LOG_CIERRE) else []
    # c) vencimientos de entradas de días anteriores
    for e in log:
        if e["estado"] == "abierta" and e["fecha"] < hoy:
            e["cierre_venc"] = round(cierre, 2)
            e["valor_venc"] = round(100 * _valor(cierre, e["strike"], e["tipo"], 0), 2)
            e["pnl_final"] = round(e["valor_venc"] - e["costo"] - 2 * COMISION, 2)
            e["estado"] = "vencida"
            e["fecha_venc"] = hoy
    log = [e for e in log if e["fecha"] != hoy]          # re-evaluar hoy sin duplicar
    nuevas = []
    ev = evaluar_dia(daily, dias, hoy)
    for k, r in (ev or {}).get("res", {}).items():
        if r.get("senal") and r["vela"] < len(v):
            j = r["vela"]
            nuevas.append(("señal E%d %s" % (k, NOMBRES[k]), TIPOS[k], v[j]["c"], v[j]["t"], j))
    j35 = next((i for i, x in enumerate(v) if x["t"] == "14:30"), None)
    if j35 is not None:
        for tipo in ("CALL", "PUT"):
            nuevas.append(("hipotética 3:35 PM", tipo, v[j35]["c"], "14:30", j35))
    for origen, tipo, S0, hora, j in nuevas:
        h, m = map(int, hora.split(":"))
        horas_hoy = max(16 - (h + m / 60 + 1), 0)
        K = _strike_100(S0, (horas_hoy + 6.5) / HORAS_ANO, tipo)
        costo = 100 * _valor(S0, K, tipo, horas_hoy + 6.5)
        valor_hoy = 100 * _valor(cierre, K, tipo, 6.5)
        signo = 1 if tipo == "CALL" else -1
        log.append({"fecha": hoy, "origen": origen, "tipo": tipo, "vela": hora, "entrada": round(S0, 2),
                    "strike": K, "costo": round(costo, 2), "cierre_hoy": round(cierre, 2),
                    "valor_cierre": round(valor_hoy, 2), "pnl_si_vende_hoy": round(valor_hoy - costo - 2 * COMISION, 2),
                    "acciones_100": round(100 * signo * (cierre / S0 - 1), 2),
                    "equilibrio": round(K + costo / 100 if tipo == "CALL" else K - costo / 100, 2),
                    "estado": "abierta"})
    log.sort(key=lambda e: (e["fecha"], e["origen"], e["tipo"]))
    os.makedirs(os.path.dirname(LOG_CIERRE), exist_ok=True)
    json.dump(log, open(LOG_CIERRE, "w"), ensure_ascii=False, indent=1)
    print(f"Cierre {hoy}: SPY {cierre:.2f}")
    for e in log:
        if e["fecha"] == hoy:
            print(f"  HOY {e['origen']} {e['tipo']} entrada {e['entrada']} ({e['vela']}) strike {e['strike']} costo ${e['costo']} "
                  f"-> valor al cierre ${e['valor_cierre']} | si vende hoy {e['pnl_si_vende_hoy']:+} | acciones {e['acciones_100']:+} | equilibrio {e['equilibrio']}")
        elif e.get("fecha_venc") == hoy:
            print(f"  VENCE {e['fecha']} {e['origen']} {e['tipo']} strike {e['strike']} costo ${e['costo']} -> valor ${e['valor_venc']} | resultado final {e['pnl_final']:+}")
    cerr = [e for e in log if e["estado"] == "vencida"]
    if cerr:
        print(f"  Acumulado de entradas vencidas: {len(cerr)} | total {sum(e['pnl_final'] for e in cerr):+.2f} | ganadas {sum(1 for e in cerr if e['pnl_final'] > 0)}")


VENTANA = {1: "10:30 (vela 9:30–10:30)", 2: "desde 11:30 (velas desde 10:30)", 4: "11:30 (vela 10:30–11:30)",
           6: "11:30 o 16:00"}


def cmd_tablero(out):
    os.makedirs(out, exist_ok=True)
    dias = load_1h()
    daily = completar_diario(load_1d(), dias)
    stats, ops = cmd_backtest(quiet=True)
    fechas = sorted(dias)
    hoy = fechas[-1]
    ev = evaluar_dia(daily, dias, hoy)
    ctx = ev["ctx"] if ev else {}
    nv = len(dias[hoy])
    hoy_rows = []
    for k in NOMBRES:
        r = (ev or {}).get("res", {}).get(k, {"senal": False, "motivo": "sin datos"})
        necesita = 1 if k == 1 else 2
        if nv < necesita:
            estado, motivo = "ESPERANDO", "la vela de la ventana aún no cierra"
        else:
            estado, motivo = ("SEÑAL " + TIPOS[k]) if r["senal"] else "SIN SEÑAL", r["motivo"]
        st = next(x for x in stats if x["estrategia"] == k)
        hoy_rows.append({"estrategia": k, "nombre": NOMBRES[k], "tipo": TIPOS[k], "ventana": VENTANA[k],
                         "estado": estado, "senal": bool(r.get("senal")) and nv >= necesita, "motivo": motivo,
                         "hora": dias[hoy][r["vela"]]["t"] if r.get("senal") and nv >= necesita else None,
                         "bt_senales": st["senales"], "bt_aciertos_pct": st["aciertos_pct"],
                         "bt_base_pct": st["base_aciertos_pct"], "bt_mov_pct": st["mov_prom_pct"]})
    contexto_rows = [{"fecha": hoy, "velas_cerradas": nv, "tendencia": ctx.get("tendencia"),
                      "zona_cara": ctx.get("zona_cara"), "gap": ctx.get("gap"),
                      "gap_pct": round(ctx.get("gap_pct", 0), 2), "cierre_prev": round(ctx.get("cierre_prev", 0), 2),
                      "ultimo": round(dias[hoy][-1]["c"], 2) if nv else None,
                      **{f"sma{k}": round(ctx[f"sma{k}"], 2) if ctx.get(f"sma{k}") else None for k in (20, 40, 100, 200)},
                      "techo20": round(ctx.get("techo20", 0), 2), "piso20": round(ctx.get("piso20", 0), 2),
                      "rsi": round(ctx["rsi"], 1) if ctx.get("rsi") else None}]
    velas = [{"sesion": f, "hora": v["t"], "o": round(v["o"], 2), "h": round(v["h"], 2), "l": round(v["l"], 2),
              "c": round(v["c"], 2)} for f in fechas[-3:] for v in dias[f]]
    hist = sorted(({"fecha": o["fecha"], "hora": o["hora"], "estrategia": k, "nombre": NOMBRES[k], "tipo": TIPOS[k],
                    "entrada": round(o["entrada"], 2), "cierre": round(o["cierre"], 2), "mov_pct": round(o["mov"], 2),
                    "acierto": "Sí" if o["acierto"] else "No"} for k in ops for o in ops[k]),
                  key=lambda x: (x["fecha"], x["hora"]), reverse=True)[:25]
    for i, h in enumerate(hist):
        h["id"] = f"{h['fecha']}-E{h['estrategia']}"
    log = json.load(open(LOG_CIERRE)) if os.path.exists(LOG_CIERRE) else []
    reg = [{"id": f"{e['fecha']}-{e['origen']}-{e['tipo']}", "fecha": e["fecha"], "origen": e["origen"], "tipo": e["tipo"],
            "entrada": e["entrada"], "strike": e["strike"], "costo": e["costo"], "pnl_si_vende_hoy": e["pnl_si_vende_hoy"],
            "pnl_final": e.get("pnl_final"), "acciones_100": e["acciones_100"],
            "estado": "vencida" if e["estado"] == "vencida" else "abierta (vence mañana)"} for e in reversed(log)]
    venc = [e for e in log if e["estado"] == "vencida"]
    resumen = [{"vencidas": len(venc), "total_final": round(sum(e["pnl_final"] for e in venc), 2),
                "ganadas_final": sum(1 for e in venc if e["pnl_final"] > 0),
                "total_si_vende_mismo_dia": round(sum(e["pnl_si_vende_hoy"] for e in log), 2),
                "ganadas_mismo_dia": sum(1 for e in log if e["pnl_si_vende_hoy"] > 0), "entradas": len(log),
                "acciones_total": round(sum(e["acciones_100"] for e in log), 2)}]
    extra = (("seminario_opciones", reg), ("seminario_opciones_resumen", resumen),
             ("seminario_sim100", tabla_sim100(ops)), ("seminario_escenario", tabla_escenario(dias[hoy][-1]["c"])))
    for name, data in extra + (("seminario_hoy", hoy_rows), ("seminario_contexto", contexto_rows),
                       ("seminario_bt", stats), ("seminario_velas", velas), ("seminario_historial", hist)):
        with open(os.path.join(out, f"{name}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        print(f"{name}.json: {len(data)} filas")


if __name__ == "__main__":
    if sys.argv[1] == "descargar":
        cmd_descargar()
    elif sys.argv[1] == "backtest":
        cmd_backtest(sys.argv[2] if len(sys.argv) > 2 else "cierre")
    elif sys.argv[1] == "cierre":
        cmd_cierre(sys.argv[2] if len(sys.argv) > 2 else None)
    elif sys.argv[1] == "tablero":
        cmd_tablero(sys.argv[2] if len(sys.argv) > 2 else os.path.join(BASE, "data", "tablero"))

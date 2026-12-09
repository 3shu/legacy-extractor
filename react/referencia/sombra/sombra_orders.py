"""Modo sombra de ORDERS: lógica heredada en Oracle frente a la API NestJS de react/referencia.

Adaptado de formstoreact `pipeline/stage5_shadow/shadow_orders.py` (de aws-samples/sample-oracleforms-to-angular,
MIT-0; ver react/ATRIBUCION.md). Mismos escenarios y comparaciones; reescrito sobre sombra/lx_sombra.py:

  LEGADO  : el PL/SQL/DML exacto de los triggers del formulario (secuencias del PRE-INSERT, triggers de BD
            trg_items_status_guard / trg_items_stock, pkg_pricing, pkg_orders), ejecutado por Oracle con
            python-oracledb como LX_SOMBRA_USUARIO.
  MODERNO : la API NestJS por HTTP, con sesión del mismo usuario (POST /api/auth/login).

Uso (raíz del proyecto; lx-oracle y la API de react/referencia levantados; LX_SOMBRA_* en .env):
  .venv/bin/python react/referencia/sombra/sombra_orders.py

EFECTOS EN LA BD: crea dos órdenes desechables (una por camino) que terminan en estado Paid, con su fila en
PAYMENTS, y consumen 6 unidades de stock del producto 1 cada una. Solo contra lx-oracle.
Salida: RESULTADOS_SOMBRA_ORDERS.md junto a este archivo; código de salida = número de diferencias.
"""

import sys
from pathlib import Path

import oracledb

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # raíz del proyecto: sombra/
from sombra.lx_sombra import Sombra, iguales_dinero  # noqa: E402

s = Sombra("ORDERS", Path(__file__).parent)
N = oracledb.NUMBER
ordenes: dict[str, int] = {}  # "legado" / "moderno" -> order_id creado en S3


def api(metodo: str, ruta: str, cuerpo: dict | None = None):
    return s.api(metodo, "/api/orders" + ruta, cuerpo)


def codigo(estado: int, cuerpo) -> int | None:
    """Código de negocio de la API solo si respondió 409 (como el original: code y HTTP 409)."""
    return (cuerpo or {}).get("code") if estado == 409 else None


@s.caso("S1 precio efectivo de línea (pkg_pricing.line_unit_price)")
def s1():
    for fila in s.consulta("SELECT product_id, pkg_pricing.line_unit_price(product_id) precio FROM products ORDER BY product_id"):
        estado, cuerpo = api("GET", f"/price/{fila['product_id']}")
        moderno = cuerpo.get("unitPrice") if estado == 200 and cuerpo else None
        s.comparar(f"precio producto {fila['product_id']}", fila["precio"], moderno, iguales_dinero)


@s.caso("S3 alta de orden + 6 x producto 1")
def s3():
    # LEGADO: lo que hace el SAVE del formulario (secuencias del PRE-INSERT; disparan los triggers de BD).
    ordenes["legado"] = int(s.plsql(
        """DECLARE v_p NUMBER; BEGIN
             SELECT order_seq.NEXTVAL INTO :oid FROM DUAL;
             v_p := pkg_pricing.line_unit_price(1);
             INSERT INTO Orders (Order_ID, Order_Data, Customer_ID, Employee_ID, Table_Number, Order_Type, Statues)
             VALUES (:oid, SYSDATE, 2, 3, 7, 'Dine-in', 'Open');
             INSERT INTO Order_Items (Item_ID, Order_id_fk, Product_id_fk, Quantity, Unit_Price, Total_Price)
             VALUES (item_seq.NEXTVAL, :oid, 1, 6, v_p, 6 * v_p);
             COMMIT;
           END;""",
        {"oid": N},
    )["oid"])
    # MODERNO: lo que hace el cliente React (precio por la API y luego POST /commit).
    unidad = api("GET", "/price/1")[1]["unitPrice"]
    estado, cuerpo = api("POST", "/commit", {
        "order": {"orderId": 0, "customerId": 2, "employeeId": 3, "tableNumber": 7, "orderType": "Dine-in", "statues": "Open"},
        "items": [{"itemId": 0, "productIdFk": 1, "quantity": 6, "unitPrice": unidad, "totalPrice": 6 * unidad}],
    })
    ordenes["moderno"] = int(cuerpo["order"]["orderId"]) if estado == 200 else -1
    for lado in ("legado", "moderno"):
        oid = ordenes[lado]
        fila = s.consulta(
            "SELECT o.statues estado, COUNT(i.item_id) lineas, SUM(i.total_price) total FROM orders o "
            "JOIN order_items i ON i.order_id_fk = o.order_id WHERE o.order_id = :oid GROUP BY o.statues",
            {"oid": oid},
        )
        real = (fila[0]["estado"], fila[0]["lineas"], fila[0]["total"]) if fila else None
        s.comparar(f"creada por camino {lado} (orden {oid})", ("Open", 1, 6 * float(unidad)), real,
                   lambda a, b: b is not None and a[:2] == b[:2] and iguales_dinero(a[2], b[2]))


@s.caso("S2 economía de la orden (pkg_pricing.order_totals)")
def s2():
    ids = [f["order_id"] for f in s.consulta(
        "SELECT DISTINCT order_id FROM orders JOIN order_items ON order_id_fk = order_id ORDER BY order_id FETCH FIRST 8 ROWS ONLY")]
    for oid in ids + [ordenes["legado"], ordenes["moderno"]]:
        r = s.plsql("BEGIN pkg_pricing.order_totals(:oid, :s, :d, :g, :q, :t); END;",
                    {"oid": oid, "s": N, "d": N, "g": N, "q": N, "t": N})
        legado = [r[k] for k in ("s", "d", "g", "q", "t")]
        estado, cuerpo = api("GET", f"/{oid}/totals")
        moderno = [cuerpo.get(k) for k in ("subtotal", "discount", "gst", "qst", "total")] if estado == 200 else f"http {estado}"
        s.comparar(f"totales orden {oid}", legado, moderno,
                   lambda a, b: isinstance(b, list) and all(iguales_dinero(x, y) for x, y in zip(a, b)))


def _guarda(caso: str, esperado: int, legado: int | None, estado: int, cuerpo) -> None:
    s.comparar(caso, legado, codigo(estado, cuerpo), lambda a, b: a == esperado == b)


@s.caso("S5 guardas de negocio (mismo código ORA en ambos lados)")
def s5():
    leg, mod = ordenes["legado"], ordenes["moderno"]
    _guarda("guarda 20002 pagar estando Open", 20002,
            s.codigo_error("BEGIN pkg_orders.set_status(:oid, 'Paid'); END;", {"oid": leg}),
            *api("POST", f"/{mod}/status", {"status": "Paid"}))
    _guarda("guarda 20003 cancelar sin motivo", 20003,
            s.codigo_error("BEGIN pkg_orders.set_status(:oid, 'Cancelled'); END;", {"oid": leg}),
            *api("POST", f"/{mod}/status", {"status": "Cancelled"}))
    _guarda("guarda 20001 stock insuficiente", 20001,
            s.codigo_error("INSERT INTO Order_Items (Item_ID, Order_id_fk, Product_id_fk, Quantity, Unit_Price, Total_Price) "
                           "VALUES (item_seq.NEXTVAL, :oid, 1, 99999, 1, 99999)", {"oid": leg}),
            *api("POST", f"/{mod}/items", {"itemId": 0, "productIdFk": 1, "quantity": 99999}))


@s.caso("S4 ciclo de vida Open -> Confirmed -> Ready -> Paid")
def s4():
    leg, mod = ordenes["legado"], ordenes["moderno"]
    sql_orden = "SELECT statues, total_amount, final_amount FROM orders WHERE order_id = :oid"
    for paso, pago in (("Confirmed", None), ("Ready", None), ("Paid", "Card")):
        if pago:
            s.plsql("BEGIN pkg_orders.set_status(:oid, :st, NULL, :pm); COMMIT; END;", {"oid": leg, "st": paso, "pm": pago})
        else:
            s.plsql("BEGIN pkg_orders.set_status(:oid, :st); COMMIT; END;", {"oid": leg, "st": paso})
        api("POST", f"/{mod}/status", {"status": paso, "payMethod": pago})
        l = tuple(s.consulta(sql_orden, {"oid": leg})[0].values())
        m = tuple(s.consulta(sql_orden, {"oid": mod})[0].values())
        s.comparar(f"ciclo de vida {paso}", l, m,
                   lambda a, b, paso=paso: a[0] == b[0] == paso and all(iguales_dinero(x, y) for x, y in zip(a[1:], b[1:])))
        if paso == "Confirmed":  # 20004: líneas congeladas fuera de Open (trigger de BD en ambos lados)
            _guarda("guarda 20004 líneas congeladas fuera de Open", 20004,
                    s.codigo_error("INSERT INTO Order_Items (Item_ID, Order_id_fk, Product_id_fk, Quantity, Unit_Price, Total_Price) "
                                   "VALUES (item_seq.NEXTVAL, :oid, 2, 1, 1, 1)", {"oid": leg}),
                    *api("POST", f"/{mod}/items", {"itemId": 0, "productIdFk": 2, "quantity": 1}))
    sql_pago = "SELECT COUNT(*) n, MAX(amount_payed) importe FROM payments WHERE order_id_fk = :oid"
    pl, pm = s.consulta(sql_pago, {"oid": leg})[0], s.consulta(sql_pago, {"oid": mod})[0]
    s.comparar("fila de pago escrita al pasar a Paid", (pl["n"], pl["importe"]), (pm["n"], pm["importe"]),
               lambda a, b: a[0] == b[0] == 1 and iguales_dinero(a[1], b[1]))


if __name__ == "__main__":
    sys.exit(s.informe())

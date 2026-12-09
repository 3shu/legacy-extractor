import { Injectable } from '@nestjs/common';
import oracledb from 'oracledb';
import { OracleService } from '../oracle.service';
import { OrderDto, OrderItemDto } from './dto';
import { CannotDeleteMasterError, lineTotal, payMethodOrDefault } from './rules';

type Conn = oracledb.Connection;
export type Order = Omit<OrderDto, 'items'> & { orderId: number; items: OrderItemDto[] };

// ORDER_DATA es DATE (sin zona). Se lee y escribe como texto 'YYYY-MM-DDTHH24:MI:SS',
// igual que lo serializa .NET, para no depender de la zona horaria de Node ni del contenedor.
const DATE_FMT = `'YYYY-MM-DD"T"HH24:MI:SS'`;
const ORDER_COLS = `ORDER_ID AS "orderId", TO_CHAR(ORDER_DATA, ${DATE_FMT}) AS "orderData",
  CUSTOMER_ID AS "customerId", EMPLOYEE_ID AS "employeeId", TOTAL_AMOUNT AS "totalAmount",
  TABLE_NUMBER AS "tableNumber", ORDER_TYPE AS "orderType", DISCOUNT AS "discount",
  FINAL_AMOUNT AS "finalAmount", STATUES AS "statues"`;
const ITEM_COLS = `ITEM_ID AS "itemId", ORDER_ID_FK AS "orderIdFk", PRODUCT_ID_FK AS "productIdFk",
  QUANTITY AS "quantity", UNIT_PRICE AS "unitPrice", TOTAL_PRICE AS "totalPrice"`;

/** '2026-11-25' | '2026-11-25T14:30:00[.sss][Z]' -> '2026-11-25T14:30:00' (se descarta la zona). */
function toOracleDate(s?: string | null): string | null {
  if (!s) return null;
  const t = s.replace(' ', 'T');
  return (t.length === 10 ? `${t}T00:00:00` : t).slice(0, 19);
}

function orderBinds(o: OrderDto) {
  return {
    orderData: toOracleDate(o.orderData),
    customerId: o.customerId ?? null,
    employeeId: o.employeeId ?? null,
    totalAmount: o.totalAmount ?? null,
    tableNumber: o.tableNumber ?? null,
    orderType: o.orderType ?? null,
    discount: o.discount ?? null,
    finalAmount: o.finalAmount ?? null,
    statues: o.statues ?? null,
  };
}

const UPDATE_ORDER_SQL = `UPDATE ORDERS SET ORDER_DATA = TO_DATE(:orderData, ${DATE_FMT}),
  CUSTOMER_ID = :customerId, EMPLOYEE_ID = :employeeId, TOTAL_AMOUNT = :totalAmount,
  TABLE_NUMBER = :tableNumber, ORDER_TYPE = :orderType, DISCOUNT = :discount,
  FINAL_AMOUNT = :finalAmount, STATUES = :statues WHERE ORDER_ID = :orderId`;

const UPDATE_ITEM_SQL = `UPDATE ORDER_ITEMS SET ORDER_ID_FK = :orderIdFk, PRODUCT_ID_FK = :productIdFk,
  QUANTITY = :quantity, UNIT_PRICE = :unitPrice, TOTAL_PRICE = :totalPrice WHERE ITEM_ID = :itemId`;

/**
 * Fachada delgada sobre el esquema app_data, réplica de OrderService.cs.
 * Las reglas de negocio de Oracle (pkg_pricing, pkg_orders, trg_items_status_guard,
 * trg_items_stock) se invocan o se disparan solas; aquí solo viven las del .fmb.
 */
@Injectable()
export class OrdersService {
  constructor(private readonly db: OracleService) {}

  getAll(): Promise<Order[]> {
    return this.db.run(async (c) => {
      const r = await c.execute<Order>(`SELECT ${ORDER_COLS} FROM ORDERS ORDER BY ORDER_ID`);
      // Como en .NET, el listado no carga las líneas (Items = lista vacía).
      return (r.rows ?? []).map((o) => ({ ...o, items: [] }));
    });
  }

  getById(orderId: number): Promise<Order | null> {
    return this.db.run((c) => this.getByIdIn(c, orderId));
  }

  getItems(orderId: number): Promise<OrderItemDto[]> {
    return this.db.run((c) => this.itemsIn(c, orderId));
  }

  /** Origen: ORDERS.fmb, PRE-INSERT (ORDERS): SELECT order_seq.NEXTVAL INTO :ORDERS.ORDER_ID. */
  nextOrderId(): Promise<number> {
    return this.db.run((c) => this.nextVal(c, 'ORDER_SEQ'));
  }

  /** Inserta la orden y sus líneas en una transacción. El orderId del cliente se ignora. */
  create(order: OrderDto): Promise<number> {
    return this.db.run(async (c) => {
      const orderId = await this.insertOrder(c, order);
      for (const item of order.items ?? []) await this.insertItem(c, { ...item, orderIdFk: orderId });
      return orderId;
    });
  }

  update(orderId: number, order: OrderDto): Promise<void> {
    return this.db.run(async (c) => {
      await c.execute(UPDATE_ORDER_SQL, { ...orderBinds(order), orderId });
    });
  }

  /**
   * Origen: ORDERS.fmb, ON-CHECK-DELETE-MASTER (ORDERS): si hay líneas en ORDER_ITEMS
   * se bloquea el borrado con el mensaje exacto y no se borra nada.
   */
  delete(orderId: number): Promise<void> {
    return this.db.run(async (c) => {
      const r = await c.execute<{ N: number }>(
        'SELECT COUNT(*) AS N FROM ORDER_ITEMS WHERE ORDER_ID_FK = :orderId', { orderId });
      if ((r.rows?.[0]?.N ?? 0) > 0) throw new CannotDeleteMasterError();
      await c.execute('DELETE FROM ORDERS WHERE ORDER_ID = :orderId', { orderId });
    });
  }

  /** Alta de línea. Los triggers de BD pueden lanzar ORA-20001 (stock) u ORA-20004 (orden no Open). */
  addItem(item: OrderItemDto): Promise<OrderItemDto> {
    return this.db.run((c) => this.insertItem(c, item));
  }

  updateItem(item: OrderItemDto): Promise<OrderItemDto> {
    return this.db.run((c) => this.updateItemIn(c, item));
  }

  deleteItem(itemId: number): Promise<void> {
    return this.db.run(async (c) => {
      await c.execute('DELETE FROM ORDER_ITEMS WHERE ITEM_ID = :itemId', { itemId });
    });
  }

  /**
   * Origen: ORDERS.fmb, COMMIT_FORM (PUSH_BUTTON10 y botones de estado). Guarda maestro y
   * detalle en UNA transacción, como CommitAsync de OrderService.cs:
   *   - la orden se inserta (ORDER_SEQ) si no existe, o se actualiza;
   *   - las líneas del cuerpo se insertan (ITEM_SEQ) o actualizan;
   *   - las líneas que ya no vienen en el cuerpo se borran (trg_items_stock repone stock);
   *   - un error de negocio en cualquier punto deshace todo.
   * items null/ausente = no tocar las líneas.
   */
  commit(order: OrderDto, items?: OrderItemDto[] | null): Promise<number> {
    return this.db.run(async (c) => {
      let orderId = order.orderId ?? 0;
      const exists = orderId > 0 && ((await c.execute<{ N: number }>(
        'SELECT COUNT(*) AS N FROM ORDERS WHERE ORDER_ID = :orderId', { orderId })).rows?.[0]?.N ?? 0) > 0;

      if (exists) await c.execute(UPDATE_ORDER_SQL, { ...orderBinds(order), orderId });
      else orderId = await this.insertOrder(c, order);

      if (items) {
        const existing = (await c.execute<{ ID: number }>(
          'SELECT ITEM_ID AS ID FROM ORDER_ITEMS WHERE ORDER_ID_FK = :orderId', { orderId })).rows!.map((r) => r.ID);
        const keep = new Set(items.filter((i) => (i.itemId ?? 0) > 0).map((i) => i.itemId));
        for (const gone of existing.filter((id) => !keep.has(id))) {
          await c.execute('DELETE FROM ORDER_ITEMS WHERE ITEM_ID = :itemId', { itemId: gone });
        }
        for (const item of items) {
          const it = { ...item, orderIdFk: orderId };
          if ((it.itemId ?? 0) > 0 && existing.includes(it.itemId!)) await this.updateItemIn(c, it);
          else await this.insertItem(c, it);
        }
      }
      return orderId;
    });
  }

  /** Origen: ORDERS.fmb, CTRL.TOTALS_BTN -> pkg_pricing.order_totals (PL/SQL, no se reimplementa). */
  totals(orderId: number) {
    return this.db.run(async (c) => {
      const out = { type: oracledb.NUMBER, dir: oracledb.BIND_OUT };
      const r = await c.execute<unknown>(
        'BEGIN pkg_pricing.order_totals(:id, :subtotal, :discount, :gst, :qst, :total); END;',
        { id: orderId, subtotal: out, discount: out, gst: out, qst: out, total: out });
      const o = r.outBinds as unknown as Record<string, number>;
      return { subtotal: o.subtotal, discount: o.discount, gst: o.gst, qst: o.qst, total: o.total };
    });
  }

  /**
   * Origen: ORDERS.fmb, CTRL.CONFIRM_BTN / READY_BTN / PAY_BTN / CANCEL_BTN -> pkg_orders.set_status
   * (PL/SQL, no se reimplementa). Errores ORA-20002/20003/20006 los traduce OracleErrorFilter.
   */
  setStatus(orderId: number, status: string, reason?: string | null, payMethod?: string | null): Promise<void> {
    return this.db.run(async (c) => {
      await c.execute('BEGIN pkg_orders.set_status(:id, :status, :reason, :method); END;', {
        id: orderId, status, reason: reason ?? null, method: payMethodOrDefault(payMethod),
      });
    });
  }

  /** Origen: ORDERS.fmb, WHEN-VALIDATE-ITEM (PRODUCT_ID_FK) -> pkg_pricing.line_unit_price (ORA-20005 si no existe). */
  unitPrice(productId: number): Promise<number> {
    return this.db.run(async (c) => {
      const r = await c.execute<{ P: number }>(
        'SELECT pkg_pricing.line_unit_price(:productId) AS P FROM DUAL', { productId });
      return r.rows![0].P;
    });
  }

  // ---- auxiliares (dentro de una transacción abierta) ----

  private async getByIdIn(c: Conn, orderId: number): Promise<Order | null> {
    const r = await c.execute<Order>(`SELECT ${ORDER_COLS} FROM ORDERS WHERE ORDER_ID = :orderId`, { orderId });
    const o = r.rows?.[0];
    return o ? { ...o, items: await this.itemsIn(c, orderId) } : null;
  }

  private async itemsIn(c: Conn, orderId: number): Promise<OrderItemDto[]> {
    const r = await c.execute<OrderItemDto>(
      `SELECT ${ITEM_COLS} FROM ORDER_ITEMS WHERE ORDER_ID_FK = :orderId ORDER BY ITEM_ID`, { orderId });
    return r.rows ?? [];
  }

  private async nextVal(c: Conn, seq: 'ORDER_SEQ' | 'ITEM_SEQ'): Promise<number> {
    const r = await c.execute<{ ID: number }>(`SELECT ${seq}.NEXTVAL AS ID FROM DUAL`);
    return r.rows![0].ID;
  }

  /** Origen: ORDERS.fmb, PRE-INSERT (ORDERS): ORDER_ID desde ORDER_SEQ.NEXTVAL. NVL(fecha, SYSDATE) como .NET. */
  private async insertOrder(c: Conn, order: OrderDto): Promise<number> {
    const orderId = await this.nextVal(c, 'ORDER_SEQ');
    await c.execute(
      `INSERT INTO ORDERS (ORDER_ID, ORDER_DATA, CUSTOMER_ID, EMPLOYEE_ID, TOTAL_AMOUNT,
         TABLE_NUMBER, ORDER_TYPE, DISCOUNT, FINAL_AMOUNT, STATUES)
       VALUES (:orderId, NVL(TO_DATE(:orderData, ${DATE_FMT}), SYSDATE), :customerId, :employeeId, :totalAmount,
         :tableNumber, :orderType, :discount, :finalAmount, :statues)`,
      { ...orderBinds(order), orderId });
    return orderId;
  }

  /**
   * Origen: ORDERS.fmb, PRE-INSERT (ORDER_ITEMS): ITEM_ID desde ITEM_SEQ.NEXTVAL;
   * WHEN-VALIDATE-ITEM: TOTAL_PRICE = NVL(QUANTITY,0)*NVL(UNIT_PRICE,0).
   */
  private async insertItem(c: Conn, item: OrderItemDto): Promise<OrderItemDto> {
    const it = { ...item, totalPrice: lineTotal(item.quantity, item.unitPrice) };
    it.itemId = await this.nextVal(c, 'ITEM_SEQ');
    await c.execute(
      `INSERT INTO ORDER_ITEMS (ITEM_ID, ORDER_ID_FK, PRODUCT_ID_FK, QUANTITY, UNIT_PRICE, TOTAL_PRICE)
       VALUES (:itemId, :orderIdFk, :productIdFk, :quantity, :unitPrice, :totalPrice)`, itemBinds(it));
    return it;
  }

  /** Origen: ORDERS.fmb, WHEN-VALIDATE-ITEM (QUANTITY): recalcula TOTAL_PRICE. */
  private async updateItemIn(c: Conn, item: OrderItemDto): Promise<OrderItemDto> {
    const it = { ...item, totalPrice: lineTotal(item.quantity, item.unitPrice) };
    await c.execute(UPDATE_ITEM_SQL, itemBinds(it));
    return it;
  }
}

function itemBinds(it: OrderItemDto) {
  return {
    itemId: it.itemId ?? null,
    orderIdFk: it.orderIdFk ?? null,
    productIdFk: it.productIdFk ?? null,
    quantity: it.quantity ?? null,
    unitPrice: it.unitPrice ?? null,
    totalPrice: it.totalPrice ?? null,
  };
}

// Reglas del formulario ORDERS.fmb reimplementadas en la API (las únicas; el resto
// vive en PL/SQL y se invoca). Ver docs/REGLAS_DE_NEGOCIO.md.

/** Origen: ORDERS.fmb, ON-CHECK-DELETE-MASTER (ORDERS). Mensaje exacto del Message(). */
export const CANNOT_DELETE_MASTER_MESSAGE =
  'Cannot delete master record when matching detail records exist.';

export class CannotDeleteMasterError extends Error {
  constructor() {
    super(CANNOT_DELETE_MASTER_MESSAGE);
  }
}

/**
 * Origen: ORDERS.fmb, WHEN-VALIDATE-ITEM (ORDER_ITEMS.QUANTITY y ORDER_ITEMS.PRODUCT_ID_FK):
 *   :ORDER_ITEMS.TOTAL_PRICE := nvl(:ORDER_ITEMS.QUANTITY, 0) * nvl(:ORDER_ITEMS.UNIT_PRICE, 0);
 */
export function lineTotal(quantity?: number | null, unitPrice?: number | null): number {
  return (quantity ?? 0) * (unitPrice ?? 0);
}

/**
 * Origen: ORDERS.fmb, WHEN-BUTTON-PRESSED (CTRL.PAY_BTN): NVL(:CTRL.PAY_METHOD, 'Cash').
 * Como OrderService.cs, una cadena en blanco también cuenta como vacía.
 */
export function payMethodOrDefault(payMethod?: string | null): string {
  return payMethod?.trim() ? payMethod : 'Cash';
}

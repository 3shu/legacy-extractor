import {
  BadRequestException, Body, Controller, Delete, Get, HttpCode, NotFoundException,
  Param, ParseIntPipe, Post, Put, Query, Res,
} from '@nestjs/common';
import { ApiConflictResponse, ApiTags } from '@nestjs/swagger';
import { CommitDto, OrderDto, OrderItemDto, SearchOrdersQuery, StatusChangeDto } from './dto';
import { Roles } from '../auth/roles.decorator';
import { OrdersService } from './orders.service';

// En .NET las rutas usan {orderId:long}: si no es número, la ruta no existe -> 404.
const Id = (name: string) => Param(name, new ParseIntPipe({ errorHttpStatusCode: 404 }));

/**
 * Réplica del contrato de OrdersController.cs (mismas rutas, verbos, cuerpos y códigos).
 * Las rutas fijas (next-id, search, commit, price) van antes que las de :orderId.
 */
@ApiTags('orders')
@ApiConflictResponse({ description: 'Regla de negocio: { code: 20001..20006, message } o bloqueo de borrado' })
@Controller('api/orders')
export class OrdersController {
  constructor(private readonly svc: OrdersService) {}

  @Get()
  getOrders() {
    return this.svc.getAll();
  }

  /** Origen: ORDERS.fmb, PRE-INSERT (ORDERS): SELECT order_seq.NEXTVAL FROM DUAL. */
  @Get('next-id')
  async nextId() {
    return { orderId: await this.svc.nextOrderId() };
  }

  /** Modo consulta de Forms (EXECUTE_QUERY): coincidencia exacta, filtrado en memoria como .NET. */
  @Get('search')
  async search(@Query() q: SearchOrdersQuery) {
    const eq = (a?: string | null, b?: string) => b === undefined || (a ?? '').toLowerCase() === b.toLowerCase();
    return (await this.svc.getAll()).filter((o) =>
      (q.orderId === undefined || o.orderId === q.orderId) &&
      (q.customerId === undefined || o.customerId === q.customerId) &&
      (q.employeeId === undefined || o.employeeId === q.employeeId) &&
      (q.tableNumber === undefined || o.tableNumber === q.tableNumber) &&
      eq(o.orderType, q.orderType) && eq(o.statues, q.statues));
  }

  /** Origen: COMMIT_FORM. Maestro + detalle en una transacción. */
  @Post('commit')
  @HttpCode(200)
  async commit(@Body() dto: CommitDto) {
    if (!dto?.order) throw new BadRequestException({ code: 0, message: 'order is required' });
    const saved = await this.svc.getById(await this.svc.commit(dto.order, dto.items));
    return { success: true, message: 'Saved.', order: saved, items: saved?.items };
  }

  /** Origen: WHEN-VALIDATE-ITEM (PRODUCT_ID_FK) -> pkg_pricing.line_unit_price. */
  @Get('price/:productId')
  async price(@Id('productId') productId: number) {
    return { productId, unitPrice: await this.svc.unitPrice(productId) };
  }

  @Get(':orderId')
  async getOrder(@Id('orderId') orderId: number) {
    return (await this.svc.getById(orderId)) ?? notFound();
  }

  @Get(':orderId/with-items')
  async withItems(@Id('orderId') orderId: number) {
    const order = (await this.svc.getById(orderId)) ?? notFound();
    return { order, items: order.items };
  }

  @Get(':orderId/items')
  getItems(@Id('orderId') orderId: number) {
    return this.svc.getItems(orderId);
  }

  /** Origen: PRE-INSERT (ORDERS). 201 + Location, como CreatedAtAction. */
  @Post()
  async create(@Body() order: OrderDto, @Res({ passthrough: true }) res: { location(url: string): void }) {
    const id = await this.svc.create(order);
    res.location(`/api/orders/${id}`);
    return this.svc.getById(id);
  }

  @Put(':orderId')
  async update(@Id('orderId') orderId: number, @Body() order: OrderDto) {
    await this.svc.update(orderId, order);
    return this.svc.getById(orderId);
  }

  /** Origen: ON-CHECK-DELETE-MASTER. 409 { success: false, message } si tiene líneas. */
  @Delete(':orderId')
  async delete(@Id('orderId') orderId: number) {
    await this.svc.delete(orderId);
    return { success: true, message: null };
  }

  @Get(':orderId/items/:itemId')
  async getItem(@Id('orderId') orderId: number, @Id('itemId') itemId: number) {
    return (await this.svc.getItems(orderId)).find((i) => i.itemId === itemId) ?? notFound();
  }

  // Las mutaciones de líneas disparan trg_items_status_guard (ORA-20004) y trg_items_stock (ORA-20001).
  @Post(':orderId/items')
  @HttpCode(200)
  addItem(@Id('orderId') orderId: number, @Body() item: OrderItemDto) {
    return this.svc.addItem({ ...item, orderIdFk: orderId });
  }

  @Put(':orderId/items/:itemId')
  updateItem(@Id('orderId') orderId: number, @Id('itemId') itemId: number, @Body() item: OrderItemDto) {
    return this.svc.updateItem({ ...item, orderIdFk: orderId, itemId });
  }

  // Como .NET: borra por ITEM_ID sin comprobar que la línea pertenezca a orderId.
  @Delete(':orderId/items/:itemId')
  @HttpCode(204)
  async deleteItem(@Id('orderId') _orderId: number, @Id('itemId') itemId: number) {
    await this.svc.deleteItem(itemId);
  }

  /** Origen: CTRL.TOTALS_BTN -> pkg_pricing.order_totals. */
  @Get(':orderId/totals')
  totals(@Id('orderId') orderId: number) {
    return this.svc.totals(orderId);
  }

  /** Origen: CTRL.CONFIRM_BTN / READY_BTN / PAY_BTN / CANCEL_BTN -> pkg_orders.set_status. */
  // DEMOSTRACIÓN del guard por rol de BD (no es una regla de ORDERS.fmb): sin LX_VENTAS -> 403.
  @Roles('LX_VENTAS')
  @Post(':orderId/status')
  @HttpCode(200)
  async setStatus(@Id('orderId') orderId: number, @Body() dto: StatusChangeDto) {
    if (!dto?.status?.trim()) throw new BadRequestException({ code: 0, message: 'status is required' });
    await this.svc.setStatus(orderId, dto.status, dto.reason, dto.payMethod);
    return { success: true, order: await this.svc.getById(orderId) };
  }
}

function notFound(): never {
  throw new NotFoundException();
}

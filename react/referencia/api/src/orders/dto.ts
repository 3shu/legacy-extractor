import { ApiPropertyOptional } from '@nestjs/swagger';
import { Type } from 'class-transformer';
import { IsArray, IsInt, IsISO8601, IsNumber, IsOptional, IsString, MaxLength, ValidateNested } from 'class-validator';

// Mismos campos (camelCase) que Order / OrderItem de OrderService.cs.
// Todos opcionales, como en .NET: los valores ausentes llegan a Oracle como NULL.

export class OrderItemDto {
  @ApiPropertyOptional({ description: 'Asignado con ITEM_SEQ.NEXTVAL al insertar; se ignora el del cliente' })
  @IsOptional() @IsNumber() itemId?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() orderIdFk?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() productIdFk?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() quantity?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() unitPrice?: number | null;
  @ApiPropertyOptional({ description: 'Lo recalcula la API: NVL(quantity,0)*NVL(unitPrice,0)' })
  @IsOptional() @IsNumber() totalPrice?: number | null;
}

export class OrderDto {
  @ApiPropertyOptional({ description: 'Asignado con ORDER_SEQ.NEXTVAL al insertar; se ignora el del cliente' })
  @IsOptional() @IsNumber() orderId?: number | null;
  @ApiPropertyOptional({ example: '2026-11-25T14:30:00', description: 'Fecha local sin zona (columna DATE)' })
  @IsOptional() @IsISO8601() orderData?: string | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() customerId?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() employeeId?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() totalAmount?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() tableNumber?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsString() @MaxLength(50) orderType?: string | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() discount?: number | null;
  @ApiPropertyOptional() @IsOptional() @IsNumber() finalAmount?: number | null;
  @ApiPropertyOptional({ description: 'Estado (nombre de columna original: STATUES)' })
  @IsOptional() @IsString() @MaxLength(50) statues?: string | null;
  @ApiPropertyOptional({ type: [OrderItemDto] })
  @IsOptional() @IsArray() @ValidateNested({ each: true }) @Type(() => OrderItemDto) items?: OrderItemDto[] | null;
}

export class CommitDto {
  @ApiPropertyOptional({ type: OrderDto })
  @IsOptional() @ValidateNested() @Type(() => OrderDto) order?: OrderDto | null;
  @ApiPropertyOptional({ type: [OrderItemDto], description: 'null = no tocar las líneas; las ausentes se borran' })
  @IsOptional() @IsArray() @ValidateNested({ each: true }) @Type(() => OrderItemDto) items?: OrderItemDto[] | null;
}

export class StatusChangeDto {
  @ApiPropertyOptional({ enum: ['Confirmed', 'Ready', 'Paid', 'Cancelled'] })
  @IsOptional() @IsString() status?: string | null;
  @ApiPropertyOptional({ description: 'Obligatorio para Cancelled (si falta: ORA-20003)' })
  @IsOptional() @IsString() reason?: string | null;
  @ApiPropertyOptional({ description: "Solo para Paid; 'Cash' si se omite" })
  @IsOptional() @IsString() payMethod?: string | null;
}

export class SearchOrdersQuery {
  @ApiPropertyOptional() @IsOptional() @Type(() => Number) @IsInt() orderId?: number;
  @ApiPropertyOptional() @IsOptional() @Type(() => Number) @IsInt() customerId?: number;
  @ApiPropertyOptional() @IsOptional() @Type(() => Number) @IsInt() employeeId?: number;
  @ApiPropertyOptional() @IsOptional() @Type(() => Number) @IsInt() tableNumber?: number;
  @ApiPropertyOptional() @IsOptional() @IsString() orderType?: string;
  @ApiPropertyOptional() @IsOptional() @IsString() statues?: string;
}

// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
import { Body, Controller, Delete, Get, HttpCode, Param, Post, Put, Query } from '@nestjs/common';
import { ApiTags } from '@nestjs/swagger';
import { SintLovService } from './sint-lov.service';
import * as dto from './dto';

/** SINT_LOV (módulo MOD_SINT_LOV). Errores ORA de negocio y de restricciones → 409 por el filtro global. */
@ApiTags('mod-sint-lov')
@Controller('api/mod-sint-lov/sint-lov')
export class SintLovController {
  constructor(private readonly svc: SintLovService) {}

  // Acciones de manual/sint-lov/reglas.ts (botones, validaciones de ítem).
  @Post('accion/:nombre')
  @HttpCode(200)
  async accion(@Param('nombre') nombre: string, @Body() cuerpo: Record<string, unknown>) {
    return (await this.svc.accion(nombre, cuerpo ?? {})) ?? {};
  }


  // Origen: BLOQUE:B02
  @Get('b02')
  listB02(@Query() q: Record<string, string | undefined>) {
    return this.svc.listB02(q);
  }

  @Post('b02')
  @HttpCode(201)
  async createB02(@Body() d: dto.RegB02) {
    await this.svc.createB02(d);
    return d;
  }

  @Put('b02/:rowid')
  async updateB02(@Param('rowid') rowid: string, @Body() d: dto.RegB02) {
    await this.svc.updateB02(rowid, d);
    return d;
  }

  @Delete('b02/:rowid')
  @HttpCode(204)
  deleteB02(@Param('rowid') rowid: string) {
    return this.svc.deleteB02(rowid);
  }

  // Origen: LOV:LV_PLAN
  @Get('lov/lv-plan')
  lovLV_PLAN(@Query() q: Record<string, string | undefined>) {
    return this.svc.lovLV_PLAN(q);
  }

  // Origen: LOV:LV_POL
  @Get('lov/lv-pol')
  lovLV_POL(@Query() q: Record<string, string | undefined>) {
    return this.svc.lovLV_POL(q);
  }

  // Origen: LOV:LV_PROD
  @Get('lov/lv-prod')
  lovLV_PROD(@Query() q: Record<string, string | undefined>) {
    return this.svc.lovLV_PROD(q);
  }
}

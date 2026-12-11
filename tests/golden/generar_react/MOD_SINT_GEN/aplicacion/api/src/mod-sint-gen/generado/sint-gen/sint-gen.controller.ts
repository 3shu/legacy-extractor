// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
import { Body, Controller, Delete, Get, HttpCode, Param, Post, Put, Query } from '@nestjs/common';
import { ApiTags } from '@nestjs/swagger';
import { SintGenService } from './sint-gen.service';
import * as dto from './dto';

/** SINT_GEN (módulo MOD_SINT_GEN). Errores ORA de negocio y de restricciones → 409 por el filtro global. */
@ApiTags('mod-sint-gen')
@Controller('api/mod-sint-gen/sint-gen')
export class SintGenController {
  constructor(private readonly svc: SintGenService) {}

  // Acciones de manual/sint-gen/reglas.ts (botones, validaciones de ítem).
  @Post('accion/:nombre')
  @HttpCode(200)
  async accion(@Param('nombre') nombre: string, @Body() cuerpo: Record<string, unknown>) {
    return (await this.svc.accion(nombre, cuerpo ?? {})) ?? {};
  }


  // Origen: BLOQUE:B01
  @Get('b01')
  listB01(@Query() q: Record<string, string | undefined>) {
    return this.svc.listB01(q);
  }

  @Post('b01')
  @HttpCode(201)
  async createB01(@Body() d: dto.RegB01) {
    await this.svc.createB01(d);
    return d;
  }

  @Put('b01/:rowid')
  async updateB01(@Param('rowid') rowid: string, @Body() d: dto.RegB01) {
    await this.svc.updateB01(rowid, d);
    return d;
  }

  @Delete('b01/:rowid')
  @HttpCode(204)
  deleteB01(@Param('rowid') rowid: string) {
    return this.svc.deleteB01(rowid);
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

  // Origen: LOV:LV_RAMOS
  @Get('lov/lv-ramos')
  lovLV_RAMOS(@Query() q: Record<string, string | undefined>) {
    return this.svc.lovLV_RAMOS(q);
  }
}

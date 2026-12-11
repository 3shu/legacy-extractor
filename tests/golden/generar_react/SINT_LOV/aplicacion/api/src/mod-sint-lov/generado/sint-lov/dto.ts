// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
// Tipos y longitudes de la instantánea de BD (db-extraer) si la hay; si no, del .fmb (SUPUESTO).
import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { IsDateString, IsNotEmpty, IsNumber, IsOptional, IsString, MaxLength } from 'class-validator';

// Evita "importado y no usado" cuando un formulario no tiene campos de algún tipo.
void [ApiProperty, ApiPropertyOptional, IsDateString, IsNotEmpty, IsNumber, IsOptional, IsString, MaxLength];


/** Registro del bloque B02 (SINT_LOV), tabla POLIZA. */
export class RegB02 {
  // Generado · Origen: ITEM:B02.CODPOL (.fmb, SUPUESTO: Char 4)
  @ApiPropertyOptional() @IsOptional() @IsString() @MaxLength(4) codpol?: string | null;
  // Generado · Origen: ITEM:B02.NUMPOL (.fmb, SUPUESTO: Number 10)
  @ApiPropertyOptional() @IsOptional() @IsNumber() numpol?: number | null;
  // Generado · Origen: ITEM:B02.CODPLAN (.fmb, SUPUESTO: Char 3)
  @ApiPropertyOptional() @IsOptional() @IsString() @MaxLength(3) codplan?: string | null;
}

// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
// Tipos y longitudes de la instantánea de BD (db-extraer) si la hay; si no, del .fmb (SUPUESTO).
import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { IsDateString, IsNotEmpty, IsNumber, IsOptional, IsString, MaxLength } from 'class-validator';

// Evita "importado y no usado" cuando un formulario no tiene campos de algún tipo.
void [ApiProperty, ApiPropertyOptional, IsDateString, IsNotEmpty, IsNumber, IsOptional, IsString, MaxLength];


/** Registro del bloque B01 (SINT_GEN), tabla CLIENTES. */
export class RegB01 {
  // Generado · Origen: ITEM:B01.CODCLI (.fmb, SUPUESTO: Number 8, Required)
  @ApiProperty() @IsNumber() codcli!: number;
  // Generado · Origen: ITEM:B01.NOMBRE (.fmb, SUPUESTO: Char 40)
  @ApiPropertyOptional() @IsOptional() @IsString() @MaxLength(40) nombre?: string | null;
}

/** Registro del bloque B02 (SINT_GEN), tabla POLIZAS. */
export class RegB02 {
  // Generado · Origen: ITEM:B02.CODCLI (.fmb, SUPUESTO: Number 8)
  @ApiPropertyOptional() @IsOptional() @IsNumber() codcli?: number | null;
  // Generado · Origen: ITEM:B02.NUMPOL (.fmb, SUPUESTO: Char 12, Required)
  @ApiProperty() @IsString() @IsNotEmpty() @MaxLength(12) numpol!: string;
  // Generado · Origen: ITEM:B02.ESTADO (.fmb, SUPUESTO: Char 1)
  @ApiPropertyOptional() @IsOptional() @IsString() @MaxLength(1) estado?: string | null;
}

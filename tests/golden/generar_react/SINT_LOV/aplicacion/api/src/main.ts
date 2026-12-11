import 'reflect-metadata';
import { Controller, Get, Module, ValidationPipe } from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import { DocumentBuilder, SwaggerModule } from '@nestjs/swagger';
import { AuthModule } from './auth/auth.controller';
import { Publica } from './auth/roles.decorator';
import { GeneradoModule } from './generado.module';
import { OracleErrorFilter } from './oracle-error.filter';

/**
 * Salud de la API. Sin cuenta técnica no se consulta Oracle aquí: cada persona entra con su usuario de BD,
 * así que Oracle se comprueba al iniciar sesión (POST /api/auth/login).
 */
@Controller('health')
class HealthController {
  @Publica()
  @Get()
  health() {
    return { status: 'healthy' };
  }
}

// Cada formulario migrado agrega su controller y su service (api/src/<mod>/<form>/).
@Module({
  imports: [AuthModule, GeneradoModule],
  controllers: [HealthController],
  providers: [],
})
class AppModule {}

async function bootstrap() {
  const app = await NestFactory.create(AppModule);
  // Solo la web local; credentials para la cookie de sesión.
  app.enableCors({ origin: `http://localhost:${process.env.LX_REACT_WEB_PORT ?? 5273}`, credentials: true });
  // whitelist: descarta propiedades desconocidas.
  app.useGlobalPipes(new ValidationPipe({ transform: true, whitelist: true }));
  app.useGlobalFilters(new OracleErrorFilter());

  const doc = new DocumentBuilder()
    .setTitle('API LX Plantilla')
    .setDescription('Migración de Oracle Forms. Las reglas de negocio viven en PL/SQL; la API las invoca.')
    .build();
  SwaggerModule.setup('api/docs', app, SwaggerModule.createDocument(app, doc));

  const port = Number(process.env.LX_REACT_API_PORT ?? 3100);
  await app.listen(port);
  console.log(`API en http://localhost:${port}  ·  Swagger en http://localhost:${port}/api/docs`);
}

bootstrap();

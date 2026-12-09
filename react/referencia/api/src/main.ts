import 'reflect-metadata';
import { Controller, Get, Module, ValidationPipe } from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import { DocumentBuilder, SwaggerModule } from '@nestjs/swagger';
import { AuthModule } from './auth/auth.controller';
import { Publica } from './auth/roles.decorator';
import { OracleErrorFilter } from './orders/oracle-error.filter';
import { OrdersController } from './orders/orders.controller';
import { OrdersService } from './orders/orders.service';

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

@Module({
  imports: [AuthModule],
  controllers: [OrdersController, HealthController],
  providers: [OrdersService],
})
class OrdersModule {}

async function bootstrap() {
  const app = await NestFactory.create(OrdersModule);
  // Solo la web local; credentials para la cookie de sesión.
  app.enableCors({ origin: `http://localhost:${process.env.LX_REACT_WEB_PORT ?? 5273}`, credentials: true });
  // whitelist: descarta propiedades desconocidas (ASP.NET también las ignora).
  app.useGlobalPipes(new ValidationPipe({ transform: true, whitelist: true }));
  app.useGlobalFilters(new OracleErrorFilter());

  const doc = new DocumentBuilder()
    .setTitle('API ORDERS (referencia legacy-extractor)')
    .setDescription('Migración del formulario Oracle Forms ORDERS. Las reglas de negocio viven en PL/SQL (pkg_pricing, pkg_orders).')
    .build();
  SwaggerModule.setup('api/docs', app, SwaggerModule.createDocument(app, doc));

  const port = Number(process.env.LX_REACT_API_PORT ?? 3100);
  await app.listen(port);
  console.log(`API en http://localhost:${port}  ·  Swagger en http://localhost:${port}/api/docs`);
}

bootstrap();

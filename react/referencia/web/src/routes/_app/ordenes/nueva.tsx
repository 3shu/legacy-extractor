import { createFileRoute } from '@tanstack/react-router'
import { OrderDetail } from '@/features/orders/order-detail'

// Origen: ORDERS.PUSH_BUTTON8 (CREATE_RECORD). El ID lo asigna la API al guardar.
export const Route = createFileRoute('/_app/ordenes/nueva')({
  component: () => <OrderDetail key='nueva' orderId={null} />,
})

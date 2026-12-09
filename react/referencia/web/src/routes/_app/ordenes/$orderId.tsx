import { createFileRoute, notFound } from '@tanstack/react-router'
import { OrderDetail } from '@/features/orders/order-detail'

export const Route = createFileRoute('/_app/ordenes/$orderId')({
  params: {
    parse: ({ orderId }) => {
      const id = Number(orderId)
      if (!Number.isInteger(id) || id <= 0) throw notFound()
      return { orderId: id }
    },
    stringify: ({ orderId }) => ({ orderId: String(orderId) }),
  },
  component: function OrderRoute() {
    const { orderId } = Route.useParams()
    // key: al cambiar de orden se descarta todo el estado de la pantalla
    // (Origen: WHEN-NEW-RECORD-INSTANCE y ON-CLEAR-DETAILS de ORDERS.fmb).
    return <OrderDetail key={orderId} orderId={orderId} />
  },
})

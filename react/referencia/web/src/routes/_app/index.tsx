import { createFileRoute, redirect } from '@tanstack/react-router'

// Origen: WHEN-NEW-FORM-INSTANCE (ORDERS.fmb): al abrir se consultan las órdenes.
export const Route = createFileRoute('/_app/')({
  beforeLoad: () => {
    throw redirect({ to: '/ordenes' })
  },
})

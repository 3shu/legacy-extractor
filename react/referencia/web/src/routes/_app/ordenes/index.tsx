import z from 'zod'
import { createFileRoute } from '@tanstack/react-router'
import { OrdersList } from '@/features/orders/orders-list'

// Estado del listado en la URL (página, filtros), como en la plantilla.
const searchSchema = z.object({
  page: z.number().optional().catch(1),
  pageSize: z.number().optional().catch(10),
  filter: z.string().optional().catch(''),
  statues: z.array(z.string()).optional().catch([]),
  orderType: z.array(z.string()).optional().catch([]),
})

export const Route = createFileRoute('/_app/ordenes/')({
  validateSearch: searchSchema,
  component: OrdersList,
})

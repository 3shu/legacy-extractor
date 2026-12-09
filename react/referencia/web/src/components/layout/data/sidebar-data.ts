import { ClipboardList, FilePlus2 } from 'lucide-react'
import { type SidebarData } from '../types'

export const sidebarData: SidebarData = {
  navGroups: [
    {
      title: 'Módulo ORDERS',
      items: [
        { title: 'Órdenes', url: '/ordenes', icon: ClipboardList },
        { title: 'Nueva orden', url: '/ordenes/nueva', icon: FilePlus2 },
      ],
    },
  ],
}

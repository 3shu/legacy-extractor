import { type SidebarData } from '../types'
import { menuGenerado } from './generado'

// Menú lateral: un solo grupo sin título con las opciones del menú de Forms, etiqueta tal cual y en su orden
// (sin MOD_*). La skill agrega cada opción al migrar su formulario.
export const sidebarData: SidebarData = {
  navGroups: [{ items: menuGenerado }],
}

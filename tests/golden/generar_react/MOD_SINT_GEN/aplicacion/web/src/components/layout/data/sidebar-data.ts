import { type SidebarData } from '../types'
import { menuGenerado } from './generado'

// Menú lateral: un grupo por módulo (nombre de modulos.yaml) con las opciones de sus formularios, etiqueta tal
// cual; un submódulo es una opción desplegable. `generar` lo engancha al menú generado.
export const sidebarData: SidebarData = {
  navGroups: menuGenerado,
}

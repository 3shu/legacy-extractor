import { useLayout } from '@/context/layout-provider'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarRail,
} from '@/components/ui/sidebar'
import { UsuarioSesion } from '@/features/auth/usuario-sesion'
import { AppTitle } from './app-title'
import { sidebarData } from './data/sidebar-data'
import { NavGroup } from './nav-group'

export function AppSidebar() {
  const { collapsible, variant } = useLayout()
  return (
    <Sidebar collapsible={collapsible} variant={variant}>
      <SidebarHeader>
        <AppTitle />
      </SidebarHeader>
      <SidebarContent>
        {sidebarData.navGroups.map((props) => (
          <NavGroup key={props.title} {...props} />
        ))}
      </SidebarContent>
      <SidebarFooter>
        <UsuarioSesion />
        <p className='px-2 text-xs text-muted-foreground group-data-[collapsible=icon]:hidden'>
          Reglas de negocio: PL/SQL en Oracle (pkg_pricing, pkg_orders).
        </p>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}

import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { LogOut } from 'lucide-react'
import { auth } from '@/lib/api'
import { Button } from '@/components/ui/button'

/** Usuario de BD conectado y botón para salir (pie del menú lateral). */
export function UsuarioSesion() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const { data } = useQuery({ queryKey: ['yo'], queryFn: auth.yo })

  async function salir() {
    await auth.logout().catch(() => undefined)
    queryClient.clear()
    await navigate({ to: '/login' })
  }

  return (
    <div className='flex items-center justify-between gap-2 px-2 group-data-[collapsible=icon]:hidden'>
      <span className='truncate text-sm font-medium'>{data?.usuario}</span>
      <Button variant='ghost' size='sm' onClick={salir}>
        <LogOut /> Salir
      </Button>
    </div>
  )
}

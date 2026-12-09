import { createFileRoute, redirect } from '@tanstack/react-router'
import { SesionExpirada, auth } from '@/lib/api'
import { AuthenticatedLayout } from '@/components/layout/authenticated-layout'

// Layout con barra lateral. Exige sesión: sin ella (o caducada) vuelve a /login.
export const Route = createFileRoute('/_app')({
  beforeLoad: async ({ context, location }) => {
    try {
      await context.queryClient.ensureQueryData({
        queryKey: ['yo'],
        queryFn: auth.yo,
      })
    } catch (e) {
      if (e instanceof SesionExpirada)
        throw redirect({ to: '/login', search: { redirect: location.href } })
      throw e
    }
  },
  component: AuthenticatedLayout,
})

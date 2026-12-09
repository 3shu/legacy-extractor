import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { auth } from '@/lib/api'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

/** Origen: pantalla de conexión de Forms (LOGON). Usuario y contraseña de la BD. */
export function LoginForm({ redirect }: { redirect?: string }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [error, setError] = useState<string>()
  const [enviando, setEnviando] = useState(false)

  async function entrar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const datos = new FormData(e.currentTarget)
    setEnviando(true)
    setError(undefined)
    try {
      const yo = await auth.login(
        String(datos.get('usuario')),
        String(datos.get('contrasena'))
      )
      queryClient.setQueryData(['yo'], yo)
      await navigate({ to: redirect ?? '/' })
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className='flex min-h-svh items-center justify-center p-4'>
      <Card className='w-full max-w-sm'>
        <CardHeader>
          <CardTitle>Iniciar sesión</CardTitle>
          <CardDescription>Con su usuario de la base de datos.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={entrar} className='grid gap-4'>
            <div className='grid gap-2'>
              <Label htmlFor='usuario'>Usuario</Label>
              <Input id='usuario' name='usuario' autoComplete='username' required autoFocus />
            </div>
            <div className='grid gap-2'>
              <Label htmlFor='contrasena'>Contraseña</Label>
              <Input
                id='contrasena'
                name='contrasena'
                type='password'
                autoComplete='current-password'
                required
              />
            </div>
            {error && (
              <p role='alert' className='text-sm text-destructive'>
                {error}
              </p>
            )}
            <Button type='submit' disabled={enviando}>
              {enviando ? 'Entrando…' : 'Entrar'}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}

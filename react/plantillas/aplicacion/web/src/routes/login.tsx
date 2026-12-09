import { createFileRoute } from '@tanstack/react-router'
import { z } from 'zod'
import { LoginForm } from '@/features/auth/login-form'

export const Route = createFileRoute('/login')({
  validateSearch: z.object({ redirect: z.string().optional() }),
  component: function Login() {
    const { redirect } = Route.useSearch()
    return <LoginForm redirect={redirect} />
  },
})

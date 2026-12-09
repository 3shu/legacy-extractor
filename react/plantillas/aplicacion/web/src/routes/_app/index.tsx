import { createFileRoute } from '@tanstack/react-router'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'

export const Route = createFileRoute('/_app/')({
  component: () => (
    <>
      <Header fixed>
        <span className='me-auto text-sm text-muted-foreground'>
          LX Plantilla
        </span>
        <ThemeSwitch />
      </Header>
      <Main>
        <h1 className='text-2xl font-bold tracking-tight'>LX Plantilla</h1>
        <p className='text-muted-foreground'>
          Elija un formulario en el menú lateral.
        </p>
      </Main>
    </>
  ),
})

import { StrictMode } from 'react'
import ReactDOM from 'react-dom/client'
import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from '@tanstack/react-query'
import { RouterProvider, createRouter } from '@tanstack/react-router'
import { ThemeProvider } from './context/theme-provider'
import { SesionExpirada } from './lib/api'
// Rutas generadas por @tanstack/router-plugin a partir de src/routes
import { routeTree } from './routeTree.gen'
import './styles/index.css'

// Sin reintentos: un error de negocio de Oracle no se arregla reintentando.
// Una sesión caducada a mitad de uso (API reiniciada, inactividad) vuelve a /login.
function alCaducar(e: unknown) {
  if (!(e instanceof SesionExpirada)) return
  queryClient.clear()
  void router.navigate({
    to: '/login',
    search: { redirect: router.state.location.href },
  })
}

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  queryCache: new QueryCache({ onError: alCaducar }),
  mutationCache: new MutationCache({ onError: alCaducar }),
})

const router = createRouter({
  routeTree,
  context: { queryClient },
  defaultPreload: 'intent',
  defaultPreloadStaleTime: 0,
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <RouterProvider router={router} />
      </ThemeProvider>
    </QueryClientProvider>
  </StrictMode>
)

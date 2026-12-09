import { toast } from 'sonner'
import { describeError, STATUS_LABELS } from '@/lib/api'
import { cn } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Header } from '@/components/layout/header'
import { ThemeSwitch } from '@/components/theme-switch'

/** Muestra un error: título en español y, debajo, el mensaje original sin traducir. */
export function showError(err: unknown, prefix?: string) {
  const { title, original } = describeError(err)
  toast.error(prefix ?? title, {
    description: prefix ? `${title}: ${original}` : original,
  })
}

const STATUS_STYLE: Record<string, string> = {
  Open: 'border-sky-500 text-sky-700 dark:text-sky-300',
  Confirmed: 'border-violet-500 text-violet-700 dark:text-violet-300',
  Ready: 'border-amber-500 text-amber-700 dark:text-amber-300',
  Paid: 'border-emerald-500 text-emerald-700 dark:text-emerald-300',
  Cancelled: 'border-rose-500 text-rose-700 dark:text-rose-300',
}

/** Estado con su etiqueta en español; el valor guardado (inglés) queda en el title. */
export function StatusBadge({ status }: { status: string | null | undefined }) {
  if (!status) return <span className='text-muted-foreground'>—</span>
  return (
    <Badge
      variant='outline'
      title={status}
      className={cn(STATUS_STYLE[status])}
    >
      {STATUS_LABELS[status] ?? status}
    </Badge>
  )
}

export function PageHeader() {
  return (
    <Header fixed>
      <span className='me-auto text-sm text-muted-foreground'>
        Formulario ORDERS · Oracle Forms → React + NestJS
      </span>
      <ThemeSwitch />
    </Header>
  )
}

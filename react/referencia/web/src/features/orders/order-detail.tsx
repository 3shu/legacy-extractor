import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import {
  Calculator,
  ChevronFirst,
  ChevronLast,
  ChevronLeft,
  ChevronRight,
  List,
  Plus,
  Save,
  Trash2,
  Undo2,
  X,
} from 'lucide-react'
import { toast } from 'sonner'
import {
  ORDER_TYPE_LABELS,
  PAY_METHODS,
  STATUS_LABELS,
  api,
  lineTotal,
  money,
  type Order,
  type OrderItem,
  type TargetStatus,
  type Totals,
} from '@/lib/api'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { Main } from '@/components/layout/main'
import { PageHeader, StatusBadge, showError } from './common'

type Header = Omit<Order, 'items' | 'orderId'>
type Line = OrderItem & { key: number }

let nextKey = 1
const toLines = (items: OrderItem[]): Line[] =>
  items.map((i) => ({ ...i, key: nextKey++ }))
const num = (v: string) => (v.trim() === '' ? null : Number(v))

// Origen: CREATE_RECORD. Como el formulario v2 (y la app Angular de muestra), una orden
// nueva nace en 'Open' para que funcione el ciclo de vida.
const BLANK: Header = {
  orderData: null,
  customerId: null,
  employeeId: null,
  totalAmount: null,
  tableNumber: null,
  orderType: null,
  discount: null,
  finalAmount: null,
  statues: 'Open',
}

/**
 * Pantalla maestro-detalle de ORDERS (bloques ORDERS + ORDER_ITEMS + CTRL del .fmb).
 * orderId null = orden nueva sin guardar.
 */
export function OrderDetail({ orderId }: { orderId: number | null }) {
  const qc = useQueryClient()
  const navigate = useNavigate()

  const orderQ = useQuery({
    queryKey: ['order', orderId],
    queryFn: () => api.get(orderId!),
    enabled: orderId != null,
  })
  const listQ = useQuery({ queryKey: ['orders'], queryFn: api.list })

  // Copia editable del registro (lo que en Forms son los ítems del bloque).
  const [header, setHeader] = useState<Header>(BLANK)
  const [lines, setLines] = useState<Line[]>([])
  const [headerDirty, setHeaderDirty] = useState(false)
  const [linesDirty, setLinesDirty] = useState(false)
  const [syncedAt, setSyncedAt] = useState(0)
  const [busy, setBusy] = useState(false)
  // Origen: WHEN-NEW-RECORD-INSTANCE: los totales se limpian al cambiar de registro
  // (el componente se monta de nuevo por cada orden, ver la ruta).
  const [totals, setTotals] = useState<Totals | null>(null)
  const [dialog, setDialog] = useState<'pay' | 'cancel' | 'delete' | null>(null)
  const [payMethod, setPayMethod] = useState('Cash')
  const [reason, setReason] = useState('')

  // Al llegar (o volver a leer) la orden de la API, se carga en el formulario.
  // Patrón de React "ajustar estado al cambiar props", sin useEffect.
  if (orderQ.data && orderQ.dataUpdatedAt !== syncedAt) {
    const { items, orderId: _id, ...rest } = orderQ.data
    setSyncedAt(orderQ.dataUpdatedAt)
    setHeader(rest)
    setLines(toLines(items))
    setHeaderDirty(false)
    setLinesDirty(false)
  }

  const dirty = headerDirty || linesDirty || orderId == null
  const setField = <K extends keyof Header>(k: K, v: Header[K]) => {
    setHeader((h) => ({ ...h, [k]: v }))
    setHeaderDirty(true)
  }
  const setLine = (key: number, patch: Partial<OrderItem>) => {
    setLines((ls) => ls.map((l) => (l.key === key ? { ...l, ...patch } : l)))
    setLinesDirty(true)
  }

  // ---- navegación entre registros (PRE_BTN, NEXT_BTN, ITEM15, ITEM16) ----
  const ids = (listQ.data ?? []).map((o) => o.orderId)
  const idx = orderId == null ? ids.length : ids.indexOf(orderId)
  const goTo = (id: number | undefined) =>
    id != null && navigate({ to: '/ordenes/$orderId', params: { orderId: id } })

  // ---- WHEN-VALIDATE-ITEM (ORDER_ITEMS.PRODUCT_ID_FK) ----
  // Origen: UNIT_PRICE := pkg_pricing.line_unit_price(PRODUCT_ID_FK) (PL/SQL, incluye happy hour).
  const onProductBlur = async (line: Line) => {
    if (line.productIdFk == null) return
    try {
      const { unitPrice } = await api.price(line.productIdFk)
      setLine(line.key, {
        unitPrice,
        totalPrice: lineTotal(line.quantity, unitPrice),
      })
    } catch (err) {
      setLine(line.key, {
        unitPrice: null,
        totalPrice: lineTotal(line.quantity, null),
      })
      showError(err)
    }
  }

  // ---- COMMIT_FORM (PUSH_BUTTON10) ----
  // Las líneas solo se envían si cambiaron: como Forms, que solo envía los registros
  // modificados. Si se enviaran siempre, trg_items_status_guard (ORA-20004) impediría
  // guardar el encabezado de una orden que ya no está en 'Open'.
  const save = async (): Promise<Order | null> => {
    try {
      const items =
        linesDirty || orderId == null
          ? lines.map(({ key: _k, ...it }) => it)
          : null
      const res = await api.commit({ ...header, orderId: orderId ?? 0 }, items)
      qc.setQueryData(['order', res.order.orderId], res.order)
      await qc.invalidateQueries({ queryKey: ['orders'] })
      toast.success('Orden guardada correctamente.')
      if (orderId == null)
        navigate({
          to: '/ordenes/$orderId',
          params: { orderId: res.order.orderId },
        })
      return res.order
    } catch (err) {
      showError(
        err,
        'No se pudo guardar la orden: revise los datos e inténtelo de nuevo.'
      )
      return null
    }
  }

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    try {
      await fn()
    } finally {
      setBusy(false)
    }
  }

  // ---- CTRL.TOTALS_BTN -> pkg_pricing.order_totals ----
  const loadTotals = async (id: number) => {
    try {
      setTotals(await api.totals(id))
    } catch (err) {
      showError(err)
    }
  }

  // ---- CTRL.CONFIRM_BTN / READY_BTN / PAY_BTN / CANCEL_BTN -> pkg_orders.set_status ----
  // Origen: si hay cambios pendientes (:System.Form_Status = 'CHANGED') se hace COMMIT_FORM
  // primero; luego set_status, COMMIT y Refresh_Order_Header; mensaje "Order N is now X.".
  const changeStatus = (
    status: TargetStatus,
    extra?: { reason?: string; payMethod?: string }
  ) =>
    run(async () => {
      if (orderId == null) {
        toast.warning('Guarde primero la orden.')
        return
      }
      if (headerDirty || linesDirty) {
        if (!(await save())) return
      }
      try {
        const res = await api.setStatus(orderId, status, extra)
        qc.setQueryData(['order', orderId], res.order)
        await qc.invalidateQueries({ queryKey: ['orders'] })
        toast.success(
          `La orden ${orderId} ahora está en estado ${STATUS_LABELS[status]} (${status}).`
        )
        setDialog(null)
        // Como la app de muestra: al confirmar, el paquete recalcula y se muestran los totales.
        if (status === 'Confirmed') await loadTotals(orderId)
      } catch (err) {
        showError(err)
      }
    })

  // ---- PUSH_BUTTON9: DELETE_RECORD; COMMIT_FORM (dispara ON-CHECK-DELETE-MASTER en la API) ----
  const remove = () =>
    run(async () => {
      try {
        await api.remove(orderId!)
        toast.success(`Orden ${orderId} eliminada.`)
        setDialog(null)
        await qc.invalidateQueries({ queryKey: ['orders'] })
        const next = ids[idx + 1] ?? ids[idx - 1]
        if (next != null) goTo(next)
        else navigate({ to: '/ordenes' })
      } catch (err) {
        setDialog(null)
        showError(err)
      }
    })

  const discard = () => {
    if (orderQ.data)
      setSyncedAt(0) // vuelve a cargar los datos de la API en el formulario
    else {
      setHeader(BLANK)
      setLines([])
      setHeaderDirty(false)
      setLinesDirty(false)
    }
  }

  if (orderId != null && orderQ.isLoading) {
    return (
      <>
        <PageHeader />
        <Main>
          <Skeleton className='h-96 w-full' />
        </Main>
      </>
    )
  }
  if (orderId != null && orderQ.error) {
    return (
      <>
        <PageHeader />
        <Main className='space-y-4'>
          <p className='text-lg font-medium'>
            No se pudo cargar la orden {orderId}.
          </p>
          <Button asChild variant='outline'>
            <Link to='/ordenes'>Volver al listado</Link>
          </Button>
        </Main>
      </>
    )
  }

  const navTitle = dirty
    ? 'Guarde o descarte los cambios antes de cambiar de registro'
    : undefined
  const linesTotal = lines.reduce(
    (s, l) => s + lineTotal(l.quantity, l.unitPrice),
    0
  )

  return (
    <>
      <PageHeader />
      <Main className='flex flex-1 flex-col gap-4'>
        {/* Encabezado + navegación entre registros */}
        <div className='flex flex-wrap items-center justify-between gap-2'>
          <div className='flex items-center gap-3'>
            <h2 className='text-2xl font-bold tracking-tight'>
              {orderId == null ? 'Nueva orden' : `Orden ${orderId}`}
            </h2>
            <StatusBadge status={header.statues} />
            {dirty && (
              <span className='text-sm text-amber-600'>
                Cambios sin guardar
              </span>
            )}
          </div>
          <div className='flex items-center gap-1' title={navTitle}>
            <Button
              variant='outline'
              size='icon'
              aria-label='Primero'
              disabled={dirty || idx <= 0}
              onClick={() => goTo(ids[0])}
            >
              <ChevronFirst />
            </Button>
            <Button
              variant='outline'
              size='icon'
              aria-label='Anterior'
              disabled={dirty || idx <= 0}
              onClick={() => goTo(ids[idx - 1])}
            >
              <ChevronLeft />
            </Button>
            <span className='px-2 text-sm text-muted-foreground tabular-nums'>
              {orderId == null ? 'nueva' : `${idx + 1} de ${ids.length}`}
            </span>
            <Button
              variant='outline'
              size='icon'
              aria-label='Siguiente'
              disabled={dirty || idx >= ids.length - 1}
              onClick={() => goTo(ids[idx + 1])}
            >
              <ChevronRight />
            </Button>
            <Button
              variant='outline'
              size='icon'
              aria-label='Último'
              disabled={dirty || idx >= ids.length - 1}
              onClick={() => goTo(ids[ids.length - 1])}
            >
              <ChevronLast />
            </Button>
          </div>
        </div>

        {/* Barra de acciones del bloque ORDERS */}
        <div className='flex flex-wrap gap-2'>
          <Button disabled={busy || !dirty} onClick={() => run(save)}>
            <Save /> Guardar
          </Button>
          <Button
            variant='outline'
            disabled={busy || !dirty || orderId == null}
            onClick={discard}
          >
            <Undo2 /> Descartar cambios
          </Button>
          <Button asChild variant='outline'>
            <Link to='/ordenes/nueva'>
              <Plus /> Nueva
            </Link>
          </Button>
          <Button
            variant='outline'
            className='text-destructive'
            disabled={busy || orderId == null}
            onClick={() => setDialog('delete')}
          >
            <Trash2 /> Eliminar
          </Button>
          {/* Origen: PUSH_BUTTON14, EXIT_FORM(NO_VALIDATE): sale sin guardar. */}
          <Button asChild variant='ghost'>
            <Link to='/ordenes'>
              <List /> Volver al listado
            </Link>
          </Button>
        </div>

        <div className='grid gap-4 lg:grid-cols-3'>
          {/* Bloque ORDERS (maestro) */}
          <Card className='lg:col-span-2'>
            <CardHeader>
              <CardTitle>Encabezado</CardTitle>
              <CardDescription>
                Bloque ORDERS. El número de orden lo asigna la API con ORDER_SEQ
                al guardar.
              </CardDescription>
            </CardHeader>
            <CardContent className='grid gap-4 sm:grid-cols-3'>
              <Field label='Fecha (Order_Data)'>
                <Input
                  type='datetime-local'
                  step={1}
                  value={header.orderData ?? ''}
                  onChange={(e) =>
                    setField('orderData', e.target.value || null)
                  }
                />
              </Field>
              <Field label='Cliente (ID)'>
                <Input
                  type='number'
                  value={header.customerId ?? ''}
                  onChange={(e) => setField('customerId', num(e.target.value))}
                />
              </Field>
              <Field label='Empleado (ID)'>
                <Input
                  type='number'
                  value={header.employeeId ?? ''}
                  onChange={(e) => setField('employeeId', num(e.target.value))}
                />
              </Field>
              <Field label='Mesa'>
                <Input
                  type='number'
                  value={header.tableNumber ?? ''}
                  onChange={(e) => setField('tableNumber', num(e.target.value))}
                />
              </Field>
              <Field label='Tipo de orden'>
                <Select
                  value={header.orderType ?? ''}
                  onValueChange={(v) => setField('orderType', v)}
                >
                  <SelectTrigger className='w-full'>
                    <SelectValue placeholder='Elegir…' />
                  </SelectTrigger>
                  <SelectContent>
                    {Object.entries(ORDER_TYPE_LABELS).map(([v, l]) => (
                      <SelectItem key={v} value={v}>
                        {l}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </Field>
              <Field label='Estado (Statues)'>
                <Input
                  readOnly
                  value={
                    header.statues
                      ? `${STATUS_LABELS[header.statues] ?? ''} (${header.statues})`
                      : ''
                  }
                  title='Solo cambia con los botones de estado (pkg_orders.set_status)'
                />
              </Field>
              <Field label='Importe total'>
                <Input
                  type='number'
                  step='0.01'
                  value={header.totalAmount ?? ''}
                  onChange={(e) => setField('totalAmount', num(e.target.value))}
                />
              </Field>
              <Field label='Descuento'>
                <Input
                  type='number'
                  step='0.01'
                  value={header.discount ?? ''}
                  onChange={(e) => setField('discount', num(e.target.value))}
                />
              </Field>
              <Field label='Importe final'>
                <Input
                  type='number'
                  step='0.01'
                  value={header.finalAmount ?? ''}
                  onChange={(e) => setField('finalAmount', num(e.target.value))}
                />
              </Field>
            </CardContent>
          </Card>

          {/* Bloque CTRL: totales y ciclo de vida */}
          <Card>
            <CardHeader>
              <CardTitle>Totales y estado</CardTitle>
              <CardDescription>
                Bloque CTRL. Calculado en Oracle por pkg_pricing.order_totals.
              </CardDescription>
            </CardHeader>
            <CardContent className='space-y-4'>
              <dl className='grid grid-cols-2 gap-y-1 text-sm tabular-nums'>
                {(
                  [
                    ['Subtotal', totals?.subtotal],
                    ['Descuento', totals?.discount],
                    ['GST', totals?.gst],
                    ['QST', totals?.qst],
                  ] as const
                ).map(([k, v]) => (
                  <Row key={k} label={k} value={v} />
                ))}
                <dt className='border-t pt-1 font-semibold'>Total a pagar</dt>
                <dd className='border-t pt-1 text-end font-semibold'>
                  {totals ? money(totals.total) : '—'}
                </dd>
              </dl>
              <Button
                variant='secondary'
                className='w-full'
                disabled={busy || orderId == null}
                onClick={() => run(() => loadTotals(orderId!))}
              >
                <Calculator /> Calcular totales
              </Button>
              <div className='grid grid-cols-2 gap-2'>
                <Button
                  variant='outline'
                  disabled={busy}
                  onClick={() => changeStatus('Confirmed')}
                >
                  Confirmar
                </Button>
                <Button
                  variant='outline'
                  disabled={busy}
                  onClick={() => changeStatus('Ready')}
                >
                  Listo
                </Button>
                <Button
                  variant='outline'
                  disabled={busy}
                  onClick={() => setDialog('pay')}
                >
                  Pagar…
                </Button>
                <Button
                  variant='outline'
                  className='text-destructive'
                  disabled={busy}
                  onClick={() => {
                    setReason('')
                    setDialog('cancel')
                  }}
                >
                  Cancelar…
                </Button>
              </div>
              <p className='text-xs text-muted-foreground'>
                Transiciones válidas (pkg_orders): Abierta → Confirmada → Lista
                → Pagada; Cancelada desde las tres primeras. Las inválidas las
                rechaza Oracle (ORA-20002).
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Bloque ORDER_ITEMS (detalle) */}
        <Card>
          <CardHeader className='flex flex-row items-start justify-between gap-2'>
            <div className='space-y-1.5'>
              <CardTitle>Líneas</CardTitle>
              <CardDescription>
                Bloque ORDER_ITEMS. Precio unitario desde
                pkg_pricing.line_unit_price al salir del producto; total de
                línea = nvl(cantidad,0) × nvl(precio,0). Solo editables con la
                orden en Abierta (trg_items_status_guard, ORA-20004).
              </CardDescription>
            </div>
            <Button
              variant='outline'
              size='sm'
              disabled={busy}
              onClick={() => {
                // Como el formulario v2: cantidad por defecto 1.
                setLines((ls) => [
                  ...ls,
                  {
                    key: nextKey++,
                    itemId: null,
                    productIdFk: null,
                    quantity: 1,
                    unitPrice: null,
                    totalPrice: null,
                  },
                ])
                setLinesDirty(true)
              }}
            >
              <Plus /> Agregar línea
            </Button>
          </CardHeader>
          <CardContent>
            <div className='overflow-hidden rounded-md border'>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className='w-24'>Línea</TableHead>
                    <TableHead className='w-36'>Producto (ID)</TableHead>
                    <TableHead className='w-32'>Cantidad</TableHead>
                    <TableHead className='text-end'>Precio unitario</TableHead>
                    <TableHead className='text-end'>Total de línea</TableHead>
                    <TableHead className='w-12' />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {lines.length === 0 && (
                    <TableRow>
                      <TableCell
                        colSpan={6}
                        className='h-16 text-center text-muted-foreground'
                      >
                        Sin líneas.
                      </TableCell>
                    </TableRow>
                  )}
                  {lines.map((l) => (
                    <TableRow key={l.key}>
                      <TableCell className='text-muted-foreground'>
                        {l.itemId ?? 'nueva'}
                      </TableCell>
                      <TableCell>
                        <Input
                          type='number'
                          aria-label='Producto'
                          value={l.productIdFk ?? ''}
                          onChange={(e) =>
                            setLine(l.key, { productIdFk: num(e.target.value) })
                          }
                          onBlur={() => onProductBlur(l)}
                        />
                      </TableCell>
                      <TableCell>
                        {/* Origen: WHEN-VALIDATE-ITEM (QUANTITY): recalcula el total de línea. */}
                        <Input
                          type='number'
                          aria-label='Cantidad'
                          value={l.quantity ?? ''}
                          onChange={(e) => {
                            const quantity = num(e.target.value)
                            setLine(l.key, {
                              quantity,
                              totalPrice: lineTotal(quantity, l.unitPrice),
                            })
                          }}
                        />
                      </TableCell>
                      <TableCell className='text-end tabular-nums'>
                        {money(l.unitPrice)}
                      </TableCell>
                      <TableCell className='text-end tabular-nums'>
                        {money(lineTotal(l.quantity, l.unitPrice))}
                      </TableCell>
                      <TableCell>
                        <Button
                          variant='ghost'
                          size='icon'
                          aria-label='Quitar línea'
                          onClick={() => {
                            setLines((ls) => ls.filter((x) => x.key !== l.key))
                            setLinesDirty(true)
                          }}
                        >
                          <X />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
                <TableFooter>
                  <TableRow>
                    <TableCell colSpan={4}>
                      Suma de líneas (sin descuentos ni impuestos)
                    </TableCell>
                    <TableCell className='text-end tabular-nums'>
                      {money(linesTotal)}
                    </TableCell>
                    <TableCell />
                  </TableRow>
                </TableFooter>
              </Table>
            </div>
            {linesDirty && (
              <p className='mt-2 text-sm text-muted-foreground'>
                Los cambios en las líneas se guardan con el botón Guardar
                (maestro y detalle en una sola transacción).
              </p>
            )}
          </CardContent>
        </Card>
      </Main>

      {/* Pagar: método de pago (Origen: NVL(:CTRL.PAY_METHOD, 'Cash')) */}
      <Dialog
        open={dialog === 'pay'}
        onOpenChange={(o) => !o && setDialog(null)}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Pagar la orden {orderId}</DialogTitle>
            <DialogDescription>
              pkg_orders.set_status registra el pago en la tabla Payments.
            </DialogDescription>
          </DialogHeader>
          <Field label='Método de pago'>
            <Select value={payMethod} onValueChange={setPayMethod}>
              <SelectTrigger className='w-full'>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(PAY_METHODS).map(([v, l]) => (
                  <SelectItem key={v} value={v}>
                    {l}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <DialogFooter>
            <Button variant='outline' onClick={() => setDialog(null)}>
              Volver
            </Button>
            <Button
              disabled={busy}
              onClick={() => changeStatus('Paid', { payMethod })}
            >
              Pagar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Cancelar: motivo obligatorio (el paquete también lo exige: ORA-20003) */}
      <Dialog
        open={dialog === 'cancel'}
        onOpenChange={(o) => !o && setDialog(null)}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Cancelar la orden {orderId}</DialogTitle>
            <DialogDescription>
              Se repone el stock de todas las líneas. El motivo es obligatorio.
            </DialogDescription>
          </DialogHeader>
          <Field label='Motivo de cancelación'>
            <Textarea
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              maxLength={200}
            />
          </Field>
          <DialogFooter>
            <Button variant='outline' onClick={() => setDialog(null)}>
              Volver
            </Button>
            <Button
              variant='destructive'
              disabled={busy || !reason.trim()}
              onClick={() => changeStatus('Cancelled', { reason })}
            >
              Cancelar orden
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={dialog === 'delete'}
        onOpenChange={(o) => !o && setDialog(null)}
        title={`¿Eliminar la orden ${orderId}?`}
        desc='Si la orden tiene líneas, el borrado se bloquea (regla ON-CHECK-DELETE-MASTER del formulario).'
        confirmText='Eliminar'
        destructive
        isLoading={busy}
        handleConfirm={remove}
      />
    </>
  )
}

function Field({
  label,
  children,
}: {
  label: string
  children: React.ReactNode
}) {
  return (
    <div className='grid gap-1.5'>
      <Label>{label}</Label>
      {children}
    </div>
  )
}

function Row({ label, value }: { label: string; value: number | undefined }) {
  return (
    <>
      <dt className='text-muted-foreground'>{label}</dt>
      <dd className='text-end'>{value == null ? '—' : money(value)}</dd>
    </>
  )
}

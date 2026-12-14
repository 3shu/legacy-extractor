// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
// Pantalla de un formulario: un listado paginado por bloque de datos (filtro, facetas, orden; «…» por fila para
// editar o borrar) + modal para alta y cambio (convenciones: Listado + modal). Maestro-detalle: clic en una fila
// del maestro la elige y el detalle se consulta con ella.
import { useEffect, useState, useSyncExternalStore } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type ColumnDef } from '@tanstack/react-table'
import { Check, ChevronsUpDown, Plus, Save } from 'lucide-react'
import { toast } from 'sonner'
import { ApiError, describeError, json, pedir } from '@/lib/api'
import { cn } from '@/lib/utils'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { ListadoRegistros } from '@/components/listado-registros'
import { aEdicion, aRegistro, avisosDe, bindsDe, faltaObligatorio, filtrosDe, GUARDADO, valoresIniciales } from './logica'
import type { Bloque, Campo, Definicion, Fila, Lov, Mensaje, Parametro, ReglasWeb } from './tipos'

/** 409 sin código ORA: regla de manual/ (la alerta del Forms); su mensaje va tal cual. */
const deNegocio = (err: unknown) => err instanceof ApiError && err.status === 409 && !err.code

// Alertas del Forms (SHOW_ALERT): modales, una tras otra en el orden en que llegan. MESSAGE sigue como aviso (toast).
let cola: string[] = []
const oyentes = new Set<() => void>()
const avisarOyentes = () => oyentes.forEach((f) => f())
function alertar(texto: string) {
  cola = [...cola, texto]
  avisarOyentes()
}
/** MESSAGE (texto) → aviso; `{ alerta }` → ventana modal. */
function avisar(m: Mensaje, tipo: 'error' | 'info' = 'error') {
  if (typeof m === 'string') toast[tipo](m)
  else alertar(m.alerta)
}

// SUPUESTO: título = el de la pantalla y botón «Aceptar» (la alerta ALERTA del cliente viene de un objeto heredado ausente).
function AlertasForms({ titulo }: { titulo: string }) {
  const actual = useSyncExternalStore(
    (f) => (oyentes.add(f), () => oyentes.delete(f)),
    () => cola[0],
  )
  function aceptar() {
    cola = cola.slice(1)
    avisarOyentes()
  }
  return (
    <AlertDialog open={actual !== undefined}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle dir='auto'>{titulo}</AlertDialogTitle>
          <AlertDialogDescription dir='auto' className='whitespace-pre-line'>{actual}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogAction onClick={aceptar}>Aceptar</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

function mostrarError(err: unknown) {
  if (deNegocio(err)) return alertar((err as ApiError).original)
  const { title, original } = describeError(err)
  toast.error(title, { description: original })
}

const tipoInput = (c: Campo) =>
  (c.tipoDato ?? '').toLowerCase().startsWith('date') ? 'date' : (c.tipoDato ?? '').toLowerCase() === 'number' ? 'number' : 'text'

type Abierto = { bloque: Bloque; fila: Fila | null }

/** Tras guardar o borrar se recargan todos los bloques de la pantalla: dos bloques sobre la misma tabla no
 *  deben quedar con valores viejos (en Forms el bloqueo del registro avisaba con FRM-40654). */
function recargarPantalla(qc: ReturnType<typeof useQueryClient>, ruta: string) {
  const base = ruta.slice(0, ruta.lastIndexOf('/') + 1)
  return qc.invalidateQueries({ predicate: (q) => String(q.queryKey[0] ?? '').startsWith(base) })
}

/** Valor de un elemento de lista sin valor (Radix Select no admite '' en un elemento). */
const NULO = '__nulo__'

const etiqueta = (reglas: ReglasWeb, c: Campo) => reglas.etiquetas?.[c.item] ?? c.etiqueta

export function PantallaGenerada({ definicion, reglas }: { definicion: Definicion; reglas: ReglasWeb }) {
  // Parámetros de la pantalla: se aplican al pulsar Enter o al salir del campo (como KEY-NEXT-ITEM).
  const [borrador, setBorrador] = useState<Record<string, string>>({})
  const [params, setParams] = useState<Record<string, string>>({})
  const [seleccion, setSeleccion] = useState<Record<string, Fila | undefined>>({})
  /** Al aplicar, cada criterio con valor pasa por su regla de manual/ (p. ej. LPAD del KEY-NEXT-ITEM). */
  function aplicar(b: Record<string, string> = borrador) {
    const n = { ...b }
    for (const [p, fn] of Object.entries(reglas.parametros ?? {})) if (fn && n[p]) n[p] = fn(n[p])
    setBorrador(n)
    setParams(n)
    // Consulta nueva del maestro: ninguna fila queda elegida y los detalles se vacían (como Forms).
    setSeleccion({})
  }
  const [abierto, setAbierto] = useState<Abierto | null>(null)

  function elegir(b: Bloque, fila: Fila) {
    if (seleccion[b.bloque] === fila) return
    // Elegir otra fila del maestro deja sin elegir los bloques que vienen después (sus detalles).
    const i = definicion.bloques.indexOf(b)
    const nueva: Record<string, Fila | undefined> = {}
    definicion.bloques.slice(0, i).forEach((x) => (nueva[x.bloque] = seleccion[x.bloque]))
    nueva[b.bloque] = fila
    setSeleccion(nueva)
  }

  function abrir(b: Bloque, fila: Fila | null) {
    if (fila) elegir(b, fila)
    setAbierto({ bloque: b, fila })
  }

  return (
    <>
      <Header fixed>
        <span dir='auto' className='me-auto text-sm text-muted-foreground'>{definicion.titulo}</span>
        <ThemeSwitch />
      </Header>
      <Main className='flex flex-col gap-6'>
        <h1 dir='auto' className='text-2xl font-bold tracking-tight'>{definicion.titulo}</h1>
        {definicion.parametros.length > 0 && (
          <div className='flex flex-wrap gap-4'>
            {definicion.parametros.map((p) => (
              <CampoParametro key={p.param} p={p} borrador={borrador} onCambiar={setBorrador} onAplicar={aplicar} />
            ))}
          </div>
        )}
        {definicion.bloques.map((b) => (
          <SeccionBloque key={b.bloque} b={b} params={params} seleccion={seleccion} reglas={reglas} onElegir={elegir} onAbrir={abrir} />
        ))}
        <AlertasForms titulo={definicion.titulo} />
      </Main>
      {abierto && (
        <ModalRegistro
          key={`${abierto.bloque.bloque}-${String(abierto.fila?.rowid_ ?? 'nuevo')}`}
          abierto={abierto}
          seleccion={seleccion}
          params={params}
          reglas={reglas}
          titulo={definicion.titulo}
          onCerrar={() => setAbierto(null)}
        />
      )}
    </>
  )
}

/** Columna de la LOV que devuelve su valor a `clave` (la que se escribe en el campo). */
const columnaDe = (lov: Lov | undefined, clave: string) => lov && Object.entries(lov.retorno).find(([, k]) => k === clave)?.[0]

/** Al elegir un valor de la LOV se copian las demás columnas de retorno (como Forms). */
function conRetorno(valores: Record<string, string>, lov: Lov | undefined, filas: Fila[] | undefined, clave: string) {
  const col = columnaDe(lov, clave)
  const elegida = col ? filas?.find((x) => String(x[col]) === valores[clave]) : undefined
  if (lov && elegida) for (const [c, k] of Object.entries(lov.retorno)) valores[k] = String(elegida[c] ?? '')
  return valores
}

/** Lista de valores (LOV): buscador con la columna de retorno en negrita y las demás columnas debajo. */
function SelectorLov({
  id,
  valor,
  filas,
  col,
  disabled,
  className,
  onElegir,
  onBlur,
}: {
  id: string
  valor: string
  filas: Fila[]
  col: string
  disabled?: boolean
  className?: string
  onElegir: (v: string) => void
  onBlur?: () => void
}) {
  const [abierto, setAbierto] = useState(false)
  // Como en Forms sin «Validar desde lista»: también se puede escribir un valor que no está en la lista.
  const [busca, setBusca] = useState('')
  const elegir = (v: string) => { onElegir(v); setAbierto(false); setBusca('') }
  const libre = busca.trim() && !filas.some((x) => String(x[col] ?? '') === busca.trim()) ? busca.trim() : ''
  return (
    <Popover open={abierto} onOpenChange={setAbierto} modal>
      <PopoverTrigger asChild>
        <Button id={id} type='button' variant='outline' role='combobox' aria-expanded={abierto} disabled={disabled}
          className={cn('w-full justify-between font-normal', className)} onBlur={onBlur}>
          <span className={cn('truncate', !valor && 'text-muted-foreground')}>{valor || 'Seleccionar…'}</span>
          <ChevronsUpDown className='opacity-50' />
        </Button>
      </PopoverTrigger>
      <PopoverContent className='w-(--radix-popover-trigger-width) min-w-64 p-0' align='start'>
        <Command>
          <CommandInput placeholder='Buscar o escribir…' value={busca} onValueChange={setBusca} />
          <CommandList>
            {!libre && <CommandEmpty>Sin resultados.</CommandEmpty>}
            <CommandGroup>
              {libre && (
                <CommandItem forceMount value={`__libre__ ${libre}`} onSelect={() => elegir(libre)}>
                  Usar «{libre}»
                </CommandItem>
              )}
              {filas.map((x, n) => {
                const v = String(x[col] ?? '')
                const resto = Object.entries(x).filter(([k]) => k !== col).map(([, w]) => String(w ?? '')).join(' · ')
                return (
                  <CommandItem key={n} value={`${v} ${resto}`} onSelect={() => elegir(v)}>
                    <div className='flex min-w-0 flex-col'>
                      <span className='font-medium'>{v}</span>
                      {resto && <span className='truncate text-xs text-muted-foreground'>{resto}</span>}
                    </div>
                    <Check className={cn('ms-auto', v === valor ? 'opacity-100' : 'opacity-0')} />
                  </CommandItem>
                )
              })}
            </CommandGroup>
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  )
}

/** Criterio de la pantalla; con LOV, sus binds salen de los demás criterios tal como se están escribiendo. */
function CampoParametro({
  p,
  borrador,
  onCambiar,
  onAplicar,
}: {
  p: Parametro
  borrador: Record<string, string>
  onCambiar: (b: Record<string, string>) => void
  onAplicar: (b?: Record<string, string>) => void
}) {
  const binds = p.lov ? bindsDe(p.lov.binds, borrador, {}) : null
  const lov = useQuery({
    queryKey: [p.lov?.ruta, binds],
    queryFn: () => pedir<Fila[]>(`${p.lov!.ruta}?${new URLSearchParams(binds ?? {})}`),
    enabled: p.lov !== null && binds !== null,
  })
  const id = `p-${p.param}`
  const col = columnaDe(p.lov ?? undefined, p.param)
  return (
    <div className='grid gap-2'>
      <Label htmlFor={id}>{p.etiqueta}</Label>
      {p.lov && col ? (
        <SelectorLov id={id} className='min-w-48' valor={borrador[p.param] ?? ''} filas={lov.data ?? []} col={col}
          onElegir={(v) => {
            const n = conRetorno({ ...borrador, [p.param]: v }, p.lov ?? undefined, lov.data, p.param)
            onCambiar(n)
            onAplicar(n)
          }} />
      ) : (
        <Input
          id={id}
          maxLength={p.longitud ?? undefined}
          value={borrador[p.param] ?? ''}
          onChange={(e) => onCambiar({ ...borrador, [p.param]: e.target.value })}
          onBlur={() => onAplicar()}
          onKeyDown={(e) => e.key === 'Enter' && onAplicar()}
        />
      )}
    </div>
  )
}

function SeccionBloque({
  b,
  params,
  seleccion,
  reglas,
  onElegir,
  onAbrir,
}: {
  b: Bloque
  params: Record<string, string>
  seleccion: Record<string, Fila | undefined>
  reglas: ReglasWeb
  onElegir: (b: Bloque, fila: Fila) => void
  onAbrir: (b: Bloque, fila: Fila | null) => void
}) {
  const qc = useQueryClient()
  const [aBorrar, setABorrar] = useState<Fila | null>(null)
  const [borrando, setBorrando] = useState(false)
  const filtros = filtrosDe(b, params, seleccion)
  const consulta = useQuery({
    queryKey: [b.ruta, filtros],
    queryFn: () => pedir<Fila[]>(`${b.ruta}?${new URLSearchParams(filtros ?? {})}`),
    enabled: filtros !== null,
  })
  // Alertas de un POST-QUERY resuelto en manual/ (la API pone `aviso_` en la fila): una por fila, como Forms.
  useEffect(() => avisosDe(consulta.data).forEach(alertar), [consulta.data])
  // MESSAGE de manual/ cuando la consulta del bloque no trae filas.
  useEffect(() => {
    const m = reglas.sinFilas?.[b.bloque]
    if (m && consulta.data?.length === 0) avisar(m, 'info')
  }, [consulta.data, reglas, b.bloque])
  const visibles = b.campos.filter((c) => c.visible)
  const columnas: ColumnDef<Fila>[] = visibles.map((c) => ({
    accessorKey: c.clave,
    header: etiqueta(reglas, c),
    cell: ({ row }) => celda(c, row.original[c.clave]),
  }))
  // Ítems con lista de valores: filtro por facetas en la barra del listado.
  const facetas = visibles
    .filter((c) => c.lista.length)
    .map((c) => ({ columnId: c.clave, title: etiqueta(reglas, c), options: c.lista.map((x) => ({ label: x.etiqueta, value: x.valor ?? '' })) }))

  // Origen: DELETE_RECORD + COMMIT_FORM (barra estándar), con confirmación.
  async function borrar() {
    setBorrando(true)
    try {
      await pedir(`${b.ruta}/${encodeURIComponent(String(aBorrar?.rowid_))}`, { method: 'DELETE' })
      await recargarPantalla(qc, b.ruta)
      const m = reglas.mensajeGuardado && b.bloque in reglas.mensajeGuardado ? reglas.mensajeGuardado[b.bloque] : GUARDADO
      if (m) toast.success(m)
      setABorrar(null)
    } catch (e) {
      mostrarError(e)
    } finally {
      setBorrando(false)
    }
  }

  return (
    <section aria-label={b.bloque} className='flex flex-col gap-2'>
      {consulta.isError && (
        <p role='alert' className='text-sm text-destructive'>
          {deNegocio(consulta.error) ? (consulta.error as ApiError).original : describeError(consulta.error).title}
        </p>
      )}
      <ListadoRegistros
        datos={consulta.data ?? []}
        columnas={columnas}
        cargando={consulta.isLoading && filtros !== null}
        filtros={facetas}
        elegida={seleccion[b.bloque]}
        onElegir={(fila) => onElegir(b, fila)}
        onAbrir={(fila) => onAbrir(b, fila)}
        onBorrar={b.operaciones.borrar ? setABorrar : undefined}
        acciones={
          b.operaciones.insertar && (
            // Origen: CREATE_RECORD (barra estándar): registro en blanco en el modal.
            <Button size='sm' className='h-8' title='CREATE_RECORD'
              disabled={filtros === null} onClick={() => onAbrir(b, null)}>
              <Plus /> Nuevo
            </Button>
          )
        }
      />
      <ConfirmDialog
        open={aBorrar !== null}
        onOpenChange={(o) => !o && !borrando && setABorrar(null)}
        title='Borrar registro'
        desc='¿Borrar el registro elegido?'
        confirmText='Borrar'
        destructive
        isLoading={borrando}
        handleConfirm={borrar}
      />
    </section>
  )
}

function celda(c: Campo, v: unknown) {
  if (v == null) return ''
  if (c.lista.length) return c.lista.find((x) => x.valor === String(v))?.etiqueta ?? String(v)
  if (tipoInput(c) === 'date') return aEdicion([c], { [c.clave]: v })[c.clave]
  return String(v)
}

function ModalRegistro({
  abierto,
  seleccion,
  params,
  reglas,
  titulo,
  onCerrar,
}: {
  abierto: Abierto
  seleccion: Record<string, Fila | undefined>
  params: Record<string, string>
  reglas: ReglasWeb
  titulo: string
  onCerrar: () => void
}) {
  const qc = useQueryClient()
  const { bloque: b, fila } = abierto
  const nuevo = fila === null
  const [ed0] = useState(() => aEdicion(b.campos, fila ?? valoresIniciales(b, seleccion)))
  const [ed, setEd] = useState(ed0)
  const [ocupado, setOcupado] = useState(false)
  const editable = nuevo ? b.operaciones.insertar : b.operaciones.actualizar
  // Binds de cada LOV (registro abierto, parámetros, filas elegidas); sin fila del maestro, la LOV va vacía.
  const pedidos = Object.entries(b.lovs).map(([n, l]) => ({ n, ruta: l.ruta, binds: bindsDe(l.binds, params, seleccion, ed) }))
  const lovs = useQuery({
    queryKey: [b.ruta, 'lovs', pedidos],
    queryFn: async () =>
      Object.fromEntries(
        await Promise.all(
          pedidos.map(async (x) => [x.n, x.binds === null ? [] : await pedir<Fila[]>(`${x.ruta}?${new URLSearchParams(x.binds)}`)] as const)
        )
      ),
    enabled: pedidos.length > 0,
  })

  function cambiar(c: Campo, v: string) {
    setEd(conRetorno({ ...ed, [c.clave]: v }, c.lov ? b.lovs[c.lov] : undefined, c.lov ? lovs.data?.[c.lov] : undefined, c.clave))
  }

  /** mensaje: undefined = el del bloque en manual/ o FRM-40400; null = ninguno. */
  async function terminar(mensaje?: string | null) {
    await recargarPantalla(qc, b.ruta)
    const m = mensaje !== undefined ? mensaje
      : reglas.mensajeGuardado && b.bloque in reglas.mensajeGuardado ? reglas.mensajeGuardado[b.bloque] : GUARDADO
    if (m) toast.success(m)
    onCerrar()
  }

  async function enviar(registro: Fila) {
    if (nuevo) await pedir(b.ruta, json('POST', registro))
    else await pedir(`${b.ruta}/${encodeURIComponent(String(fila.rowid_))}`, json('PUT', registro))
  }

  async function guardar() {
    const registro = aRegistro(b.campos, ed)
    const falta = faltaObligatorio(b.campos, registro) ?? reglas.validar?.[b.bloque]?.(registro) ?? null
    if (falta) return avisar(falta)
    setOcupado(true)
    try {
      await enviar(registro)
      await terminar()
    } catch (e) {
      mostrarError(e)
    } finally {
      setOcupado(false)
    }
  }

  // Origen: WHEN-BUTTON-PRESSED del botón (manual/).
  async function pulsar(item: string) {
    setOcupado(true)
    try {
      const r = await reglas.botones![item]!(aRegistro(b.campos, ed))
      if (r) await enviar(r.guardar)
      await terminar(r ? r.mensaje : null)
    } catch (e) {
      mostrarError(e)
    } finally {
      setOcupado(false)
    }
  }

  // Origen: WHEN-VALIDATE-ITEM (manual/), al salir del campo si cambió (como Forms).
  async function validarItem(c: Campo) {
    const fn = reglas.validarItem?.[c.item]
    if (!fn || ed[c.clave] === ed0[c.clave]) return
    try {
      const r = await fn(ed)
      if (r) {
        if (r.mensaje) avisar(r.mensaje)
        if (r.valores) setEd((x) => ({ ...x, ...r.valores }))
      }
    } catch (e) {
      mostrarError(e)
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && !ocupado && onCerrar()}>
      <DialogContent className='max-h-[90vh] overflow-y-auto sm:max-w-lg'>
        <DialogHeader>
          <DialogTitle dir='auto'>{titulo}</DialogTitle>
        </DialogHeader>
        <div className='grid gap-4'>
          {b.campos
            .filter((c) => c.visible)
            .map((c) => {
              const id = `${b.bloque}-${c.clave}`
              const deshabilitado = !editable || c.soloLectura
              const lov = c.lov ? lovs.data?.[c.lov] : undefined
              const colLov = c.lov && Object.entries(b.lovs[c.lov]?.retorno ?? {}).find(([, k]) => k === c.clave)?.[0]
              return (
                <div key={c.clave} className='grid grid-cols-6 items-center gap-x-4 gap-y-1'>
                  <Label htmlFor={id} className='col-span-2'>{etiqueta(reglas, c)}</Label>
                  {c.lista.length ? (
                    <Select value={ed[c.clave] ?? ''} disabled={deshabilitado} onValueChange={(v) => cambiar(c, v === NULO ? '' : v)}>
                      <SelectTrigger id={id} className='col-span-4 w-full' onBlur={() => validarItem(c)}>
                        <SelectValue placeholder='Seleccionar…' />
                      </SelectTrigger>
                      <SelectContent>
                        {c.lista.map((x) => (
                          <SelectItem key={`${x.valor}`} value={x.valor ?? NULO}>{x.etiqueta}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  ) : c.lov && colLov ? (
                    <SelectorLov id={id} className='col-span-4' valor={ed[c.clave] ?? ''} filas={lov ?? []} col={colLov}
                      disabled={deshabilitado} onElegir={(v) => cambiar(c, v)} onBlur={() => validarItem(c)} />
                  ) : (
                    <Input id={id} className='col-span-4' type={tipoInput(c)} disabled={deshabilitado} maxLength={c.longitud ?? undefined}
                      value={ed[c.clave]} onChange={(e) => cambiar(c, e.target.value)} onBlur={() => validarItem(c)} />
                  )}
                </div>
              )
            })}
        </div>
        <DialogFooter className='flex-wrap gap-2'>
          {!nuevo && b.botones.filter((x) => reglas.botones?.[x.item]).map((x) => (
            <Button key={x.item} variant='outline' disabled={ocupado} onClick={() => pulsar(x.item)}>
              {x.etiqueta}
            </Button>
          ))}
          {editable && (
            <Button title='COMMIT_FORM' disabled={ocupado} onClick={guardar}>
              <Save /> Guardar
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

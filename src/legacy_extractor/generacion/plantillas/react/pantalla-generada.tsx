// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
// Pantalla de un formulario: un listado paginado por bloque de datos + modal para alta, cambio y borrado
// (convenciones: Listado + modal). Maestro-detalle: el detalle se consulta con la fila elegida del maestro.
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type ColumnDef } from '@tanstack/react-table'
import { Plus, Save, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { describeError, json, pedir } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { ThemeSwitch } from '@/components/theme-switch'
import { ListadoRegistros } from '@/components/listado-registros'
import { aEdicion, aRegistro, faltaObligatorio, filtrosDe, GUARDADO, valoresIniciales } from './logica'
import type { Bloque, Campo, Definicion, Fila, ReglasWeb } from './tipos'

function mostrarError(err: unknown) {
  const { title, original } = describeError(err)
  toast.error(title, { description: original })
}

const tipoInput = (c: Campo) =>
  (c.tipoDato ?? '').toLowerCase().startsWith('date') ? 'date' : (c.tipoDato ?? '').toLowerCase() === 'number' ? 'number' : 'text'

type Abierto = { bloque: Bloque; fila: Fila | null }

export function PantallaGenerada({ definicion, reglas }: { definicion: Definicion; reglas: ReglasWeb }) {
  // Parámetros de la pantalla: se aplican al pulsar Enter o al salir del campo (como KEY-NEXT-ITEM).
  const [borrador, setBorrador] = useState<Record<string, string>>({})
  const [params, setParams] = useState<Record<string, string>>({})
  const [seleccion, setSeleccion] = useState<Record<string, Fila | undefined>>({})
  const [abierto, setAbierto] = useState<Abierto | null>(null)

  function abrir(b: Bloque, fila: Fila | null) {
    if (fila) {
      // Elegir otra fila del maestro deja sin elegir los bloques que vienen después (sus detalles).
      const i = definicion.bloques.indexOf(b)
      const nueva: Record<string, Fila | undefined> = {}
      definicion.bloques.slice(0, i).forEach((x) => (nueva[x.bloque] = seleccion[x.bloque]))
      nueva[b.bloque] = fila
      setSeleccion(nueva)
    }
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
              <div key={p.param} className='grid gap-2'>
                <Label htmlFor={`p-${p.param}`}>{p.etiqueta}</Label>
                <Input
                  id={`p-${p.param}`}
                  maxLength={p.longitud ?? undefined}
                  value={borrador[p.param] ?? ''}
                  onChange={(e) => setBorrador({ ...borrador, [p.param]: e.target.value })}
                  onBlur={() => setParams(borrador)}
                  onKeyDown={(e) => e.key === 'Enter' && setParams(borrador)}
                />
              </div>
            ))}
          </div>
        )}
        {definicion.bloques.map((b) => (
          <SeccionBloque key={b.bloque} b={b} params={params} seleccion={seleccion} onAbrir={abrir} />
        ))}
      </Main>
      {abierto && (
        <ModalRegistro
          key={`${abierto.bloque.bloque}-${String(abierto.fila?.rowid_ ?? 'nuevo')}`}
          abierto={abierto}
          seleccion={seleccion}
          reglas={reglas}
          titulo={definicion.titulo}
          onCerrar={() => setAbierto(null)}
        />
      )}
    </>
  )
}

function SeccionBloque({
  b,
  params,
  seleccion,
  onAbrir,
}: {
  b: Bloque
  params: Record<string, string>
  seleccion: Record<string, Fila | undefined>
  onAbrir: (b: Bloque, fila: Fila | null) => void
}) {
  const filtros = filtrosDe(b, params, seleccion)
  const consulta = useQuery({
    queryKey: [b.ruta, filtros],
    queryFn: () => pedir<Fila[]>(`${b.ruta}?${new URLSearchParams(filtros ?? {})}`),
    enabled: filtros !== null,
  })
  const columnas: ColumnDef<Fila>[] = b.campos
    .filter((c) => c.visible)
    .map((c) => ({ accessorKey: c.clave, header: c.etiqueta, cell: ({ row }) => celda(c, row.original[c.clave]) }))
  return (
    <section aria-label={b.bloque} className='flex flex-col gap-2'>
      {b.operaciones.insertar && (
        <div className='flex justify-end'>
          {/* Origen: CREATE_RECORD (barra estándar): registro en blanco en el modal. */}
          <Button size='icon' variant='outline' aria-label='CREATE_RECORD' title='CREATE_RECORD'
            disabled={filtros === null} onClick={() => onAbrir(b, null)}>
            <Plus />
          </Button>
        </div>
      )}
      {consulta.isError && (
        <p role='alert' className='text-sm text-destructive'>{describeError(consulta.error).title}</p>
      )}
      <ListadoRegistros
        datos={consulta.data ?? []}
        columnas={columnas}
        cargando={consulta.isLoading && filtros !== null}
        onAbrir={(fila) => onAbrir(b, fila)}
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
  reglas,
  titulo,
  onCerrar,
}: {
  abierto: Abierto
  seleccion: Record<string, Fila | undefined>
  reglas: ReglasWeb
  titulo: string
  onCerrar: () => void
}) {
  const qc = useQueryClient()
  const { bloque: b, fila } = abierto
  const nuevo = fila === null
  const [ed, setEd] = useState(() => aEdicion(b.campos, fila ?? valoresIniciales(b, seleccion)))
  const [ocupado, setOcupado] = useState(false)
  const editable = nuevo ? b.operaciones.insertar : b.operaciones.actualizar
  const lovs = useQuery({
    queryKey: [b.ruta, 'lovs'],
    queryFn: async () =>
      Object.fromEntries(
        await Promise.all(Object.entries(b.lovs).map(async ([n, l]) => [n, await pedir<Fila[]>(l.ruta)] as const))
      ),
    enabled: Object.keys(b.lovs).length > 0,
  })

  function cambiar(c: Campo, v: string) {
    const nuevoEd = { ...ed, [c.clave]: v }
    // LOV: al elegir un valor se copian las demás columnas de retorno (como Forms).
    const lov = c.lov ? b.lovs[c.lov] : undefined
    const col = lov && Object.entries(lov.retorno).find(([, clave]) => clave === c.clave)?.[0]
    const elegida = col ? lovs.data?.[c.lov!]?.find((x) => String(x[col]) === v) : undefined
    if (lov && elegida)
      for (const [colRet, clave] of Object.entries(lov.retorno)) nuevoEd[clave] = String(elegida[colRet] ?? '')
    setEd(nuevoEd)
  }

  async function terminar() {
    await qc.invalidateQueries({ queryKey: [b.ruta] })
    toast.success(GUARDADO)
    onCerrar()
  }

  async function guardar() {
    const registro = aRegistro(b.campos, ed)
    const falta = faltaObligatorio(b.campos, registro) ?? reglas.validar?.[b.bloque]?.(registro) ?? null
    if (falta) return toast.error(falta)
    setOcupado(true)
    try {
      if (nuevo) await pedir(b.ruta, json('POST', registro))
      else await pedir(`${b.ruta}/${encodeURIComponent(String(fila.rowid_))}`, json('PUT', registro))
      await terminar()
    } catch (e) {
      mostrarError(e)
    } finally {
      setOcupado(false)
    }
  }

  async function borrar() {
    setOcupado(true)
    try {
      await pedir(`${b.ruta}/${encodeURIComponent(String(fila?.rowid_))}`, { method: 'DELETE' })
      await terminar()
    } catch (e) {
      mostrarError(e)
    } finally {
      setOcupado(false)
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && !ocupado && onCerrar()}>
      <DialogContent className='max-h-[90vh] overflow-y-auto'>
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
                <div key={c.clave} className='grid gap-2'>
                  <Label htmlFor={id}>{c.etiqueta}</Label>
                  {c.lista.length ? (
                    <select id={id} disabled={deshabilitado} value={ed[c.clave]}
                      className='h-9 rounded-md border bg-transparent px-3 text-sm'
                      onChange={(e) => cambiar(c, e.target.value)}>
                      <option value='' />
                      {c.lista.map((x) => (
                        <option key={`${x.valor}`} value={x.valor ?? ''}>{x.etiqueta}</option>
                      ))}
                    </select>
                  ) : (
                    <Input id={id} type={tipoInput(c)} disabled={deshabilitado} maxLength={c.longitud ?? undefined}
                      list={lov ? `${id}-lov` : undefined} value={ed[c.clave]}
                      onChange={(e) => cambiar(c, e.target.value)} />
                  )}
                  {lov && colLov && (
                    <datalist id={`${id}-lov`}>
                      {lov.map((x, n) => (
                        <option key={n} value={String(x[colLov] ?? '')}>
                          {Object.entries(x).filter(([k]) => k !== colLov).map(([, v]) => String(v ?? '')).join(' · ')}
                        </option>
                      ))}
                    </datalist>
                  )}
                </div>
              )
            })}
        </div>
        <DialogFooter>
          {!nuevo && b.operaciones.borrar && (
            <Button variant='destructive' size='icon' aria-label='DELETE_RECORD' title='DELETE_RECORD'
              disabled={ocupado} onClick={borrar}>
              <Trash2 />
            </Button>
          )}
          {editable && (
            <Button size='icon' aria-label='COMMIT_FORM' title='COMMIT_FORM' disabled={ocupado} onClick={guardar}>
              <Save />
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

import { type ReactNode, useState } from 'react'
import {
  type ColumnDef,
  type ColumnFiltersState,
  type FilterFn,
  type HeaderContext,
  type SortingState,
  type VisibilityState,
  flexRender,
  getCoreRowModel,
  getFacetedRowModel,
  getFacetedUniqueValues,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table'
import { DotsHorizontalIcon } from '@radix-ui/react-icons'
import { Pencil, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { DataTableColumnHeader, DataTablePagination, DataTableToolbar } from '@/components/data-table'

/** Filtro por facetas de una columna (lista de valores del ítem). */
export type FiltroFacetas = { columnId: string; title: string; options: { label: string; value: string }[] }

type Props<T> = {
  datos: T[]
  /** Columnas de TanStack; una cabecera de texto se vuelve ordenable y da el nombre en «Columnas». */
  columnas: ColumnDef<T>[]
  cargando?: boolean
  filtros?: FiltroFacetas[]
  /** Fila elegida (maestro-detalle: el detalle se consulta con ella). */
  elegida?: T
  /** Clic en la fila; sin onElegir, el clic abre el registro (onAbrir). */
  onElegir?: (fila: T) => void
  /** Abre el registro en el modal (Editar del menú «…», doble clic o Enter). */
  onAbrir: (fila: T) => void
  /** Sin onBorrar el bloque no permite borrar: el menú de la fila no muestra Borrar. */
  onBorrar?: (fila: T) => void
  /** Botones a la derecha de la barra (p. ej. alta de registro). */
  acciones?: ReactNode
}

const enLista: FilterFn<unknown> = (row, id, valor: string[]) => valor.includes(String(row.getValue(id) ?? ''))

/**
 * Bloque de Forms (de uno o varios registros): listado con filtro, facetas, orden, columnas visibles y la
 * paginación estándar de la plantilla. Clic en la fila = elegirla; «…» = editar (modal) o borrar.
 */
export function ListadoRegistros<T>({ datos, columnas, cargando, filtros = [], elegida, onElegir, onAbrir, onBorrar, acciones }: Props<T>) {
  const [pagination, setPagination] = useState({ pageIndex: 0, pageSize: 10 })
  const [sorting, setSorting] = useState<SortingState>([])
  const [columnFilters, setColumnFilters] = useState<ColumnFiltersState>([])
  const [globalFilter, setGlobalFilter] = useState('')
  const [columnVisibility, setColumnVisibility] = useState<VisibilityState>({})
  const defs: ColumnDef<T>[] = [
    ...columnas.map((c): ColumnDef<T> => {
      const titulo = typeof c.header === 'string' ? c.header : undefined
      const id = c.id ?? ('accessorKey' in c ? String(c.accessorKey) : undefined)
      return {
        ...c,
        ...(titulo && {
          meta: { ...c.meta, title: titulo },
          header: ({ column }: HeaderContext<T, unknown>) => <DataTableColumnHeader column={column} title={titulo} />,
        }),
        ...(filtros.some((x) => x.columnId === id) && { filterFn: enLista as FilterFn<T> }),
      } as ColumnDef<T>
    }),
    {
      id: 'acciones_',
      enableSorting: false,
      enableHiding: false,
      cell: ({ row }) => (
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button variant='ghost' className='h-8 w-8 p-0' aria-label='Acciones' onClick={(e) => e.stopPropagation()}>
              <DotsHorizontalIcon className='h-4 w-4' />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align='end' className='w-40' onClick={(e) => e.stopPropagation()}>
            <DropdownMenuItem onClick={() => onAbrir(row.original)}>
              Editar
              <DropdownMenuShortcut><Pencil size={16} /></DropdownMenuShortcut>
            </DropdownMenuItem>
            {onBorrar && (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuItem className='text-red-500!' onClick={() => onBorrar(row.original)}>
                  Borrar
                  <DropdownMenuShortcut><Trash2 size={16} /></DropdownMenuShortcut>
                </DropdownMenuItem>
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    },
  ]
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: datos,
    columns: defs,
    state: { pagination, sorting, columnFilters, globalFilter, columnVisibility },
    onPaginationChange: setPagination,
    onSortingChange: setSorting,
    onColumnFiltersChange: setColumnFilters,
    onGlobalFilterChange: setGlobalFilter,
    onColumnVisibilityChange: setColumnVisibility,
    globalFilterFn: 'includesString',
    autoResetPageIndex: false,
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFacetedRowModel: getFacetedRowModel(),
    getFacetedUniqueValues: getFacetedUniqueValues(),
    getPaginationRowModel: getPaginationRowModel(),
  })
  // Tras borrar la última fila de la última página (o filtrar), se vuelve a una página que exista.
  const ultima = Math.max(table.getPageCount() - 1, 0)
  if (pagination.pageIndex > ultima) setPagination({ ...pagination, pageIndex: ultima })

  return (
    <div className='flex flex-col gap-4'>
      <div className='flex items-center gap-2'>
        <div className='flex-1'>
          <DataTableToolbar table={table} filters={filtros} />
        </div>
        {acciones}
      </div>
      <div className='overflow-hidden rounded-md border'>
        <Table>
          <TableHeader>
            {table.getHeaderGroups().map((hg) => (
              <TableRow key={hg.id}>
                {hg.headers.map((h) => (
                  <TableHead key={h.id}>{h.isPlaceholder ? null : flexRender(h.column.columnDef.header, h.getContext())}</TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {cargando ? (
              <TableRow>
                <TableCell colSpan={defs.length}>
                  <Skeleton className='h-8 w-full' />
                </TableCell>
              </TableRow>
            ) : table.getRowModel().rows.length ? (
              table.getRowModel().rows.map((row) => (
                <TableRow
                  key={row.id}
                  className='cursor-pointer'
                  tabIndex={0}
                  data-state={row.original === elegida ? 'selected' : undefined}
                  onClick={() => (onElegir ?? onAbrir)(row.original)}
                  onDoubleClick={() => onAbrir(row.original)}
                  onKeyDown={(e) => e.key === 'Enter' && onAbrir(row.original)}
                >
                  {row.getVisibleCells().map((cell) => (
                    <TableCell key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</TableCell>
                  ))}
                </TableRow>
              ))
            ) : (
              <TableRow>
                <TableCell colSpan={defs.length} className='h-24 text-center'>
                  No data found.
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>
      <DataTablePagination table={table} />
    </div>
  )
}

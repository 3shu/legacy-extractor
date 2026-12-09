import { useState } from 'react'
import {
  type ColumnDef,
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  useReactTable,
} from '@tanstack/react-table'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { DataTablePagination } from '@/components/data-table'

type Props<T> = {
  datos: T[]
  columnas: ColumnDef<T>[]
  cargando?: boolean
  /** Clic en una fila: abre el formulario modal del registro. */
  onAbrir: (fila: T) => void
}

/**
 * Bloque de Forms (de uno o varios registros): listado con la paginación estándar de la plantilla.
 * El registro se edita/borra en un modal (convenciones: Listado + modal).
 */
export function ListadoRegistros<T>({ datos, columnas, cargando, onAbrir }: Props<T>) {
  const [pagination, setPagination] = useState({ pageIndex: 0, pageSize: 10 })
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: datos,
    columns: columnas,
    state: { pagination },
    onPaginationChange: setPagination,
    autoResetPageIndex: false,
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
  })
  // Tras borrar la última fila de la última página, se vuelve a una página que exista.
  const ultima = Math.max(table.getPageCount() - 1, 0)
  if (pagination.pageIndex > ultima) setPagination({ ...pagination, pageIndex: ultima })

  return (
    <div className='flex flex-col gap-4'>
      <div className='overflow-hidden rounded-md border'>
        <Table>
          <TableHeader>
            {table.getHeaderGroups().map((hg) => (
              <TableRow key={hg.id}>
                {hg.headers.map((h) => (
                  <TableHead key={h.id}>{flexRender(h.column.columnDef.header, h.getContext())}</TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {cargando ? (
              <TableRow>
                <TableCell colSpan={columnas.length}>
                  <Skeleton className='h-8 w-full' />
                </TableCell>
              </TableRow>
            ) : table.getRowModel().rows.length ? (
              table.getRowModel().rows.map((row) => (
                <TableRow
                  key={row.id}
                  className='cursor-pointer'
                  tabIndex={0}
                  onClick={() => onAbrir(row.original)}
                  onKeyDown={(e) => e.key === 'Enter' && onAbrir(row.original)}
                >
                  {row.getVisibleCells().map((cell) => (
                    <TableCell key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</TableCell>
                  ))}
                </TableRow>
              ))
            ) : (
              <TableRow>
                <TableCell colSpan={columnas.length} className='h-24 text-center'>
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

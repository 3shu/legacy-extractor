import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, getRouteApi, useNavigate } from '@tanstack/react-router'
import {
  type ColumnDef,
  type SortingState,
  flexRender,
  getCoreRowModel,
  getFacetedRowModel,
  getFacetedUniqueValues,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table'
import { FilePlus2 } from 'lucide-react'
import {
  ORDER_TYPE_LABELS,
  STATUS_LABELS,
  api,
  describeError,
  money,
  type Order,
} from '@/lib/api'
import { useTableUrlState } from '@/hooks/use-table-url-state'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  DataTableColumnHeader,
  DataTablePagination,
  DataTableToolbar,
} from '@/components/data-table'
import { Main } from '@/components/layout/main'
import { PageHeader, StatusBadge } from './common'

const route = getRouteApi('/_app/ordenes/')

const options = (labels: Record<string, string>) =>
  Object.entries(labels).map(([value, label]) => ({ value, label }))

const inList = (
  row: { getValue: (id: string) => unknown },
  id: string,
  value: string[]
) => value.includes(String(row.getValue(id)))

const columns: ColumnDef<Order>[] = [
  {
    accessorKey: 'orderId',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Orden' />
    ),
    cell: ({ row }) => (
      <Link
        to='/ordenes/$orderId'
        params={{ orderId: row.original.orderId }}
        className='font-medium underline-offset-4 hover:underline'
        onClick={(e) => e.stopPropagation()}
      >
        {row.original.orderId}
      </Link>
    ),
    enableHiding: false,
  },
  {
    accessorKey: 'orderData',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Fecha' />
    ),
    cell: ({ row }) => row.original.orderData?.replace('T', ' ').slice(0, 16),
  },
  {
    accessorKey: 'customerId',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Cliente' />
    ),
  },
  {
    accessorKey: 'employeeId',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Empleado' />
    ),
  },
  {
    accessorKey: 'tableNumber',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Mesa' />
    ),
  },
  {
    accessorKey: 'orderType',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Tipo' />
    ),
    cell: ({ row }) =>
      ORDER_TYPE_LABELS[row.original.orderType ?? ''] ?? row.original.orderType,
    filterFn: inList,
  },
  {
    accessorKey: 'statues',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Estado' />
    ),
    cell: ({ row }) => <StatusBadge status={row.original.statues} />,
    filterFn: inList,
  },
  {
    accessorKey: 'finalAmount',
    header: ({ column }) => (
      <DataTableColumnHeader column={column} title='Importe final' />
    ),
    cell: ({ row }) => (
      <div className='text-end tabular-nums'>
        {money(row.original.finalAmount)}
      </div>
    ),
  },
]

/** Origen: WHEN-NEW-FORM-INSTANCE (EXECUTE_QUERY): al entrar se consultan todas las órdenes. */
export function OrdersList() {
  const navigate = useNavigate()
  const {
    data = [],
    isLoading,
    error,
  } = useQuery({ queryKey: ['orders'], queryFn: api.list })
  const [sorting, setSorting] = useState<SortingState>([])

  const {
    globalFilter,
    onGlobalFilterChange,
    columnFilters,
    onColumnFiltersChange,
    pagination,
    onPaginationChange,
    ensurePageInRange,
  } = useTableUrlState({
    search: route.useSearch(),
    navigate: route.useNavigate(),
    pagination: { defaultPage: 1, defaultPageSize: 10 },
    globalFilter: { enabled: true, key: 'filter' },
    columnFilters: [
      { columnId: 'statues', searchKey: 'statues', type: 'array' },
      { columnId: 'orderType', searchKey: 'orderType', type: 'array' },
    ],
  })

  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data,
    columns,
    state: { sorting, columnFilters, globalFilter, pagination },
    onSortingChange: setSorting,
    // Búsqueda libre por número de orden, cliente, empleado o mesa.
    globalFilterFn: (row, _id, value) => {
      const q = String(value).trim()
      const o = row.original
      return [o.orderId, o.customerId, o.employeeId, o.tableNumber].some(
        (v) => String(v ?? '') === q
      )
    },
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFacetedRowModel: getFacetedRowModel(),
    getFacetedUniqueValues: getFacetedUniqueValues(),
    onPaginationChange,
    onGlobalFilterChange,
    onColumnFiltersChange,
  })

  const pageCount = table.getPageCount()
  useEffect(() => {
    ensurePageInRange(pageCount)
  }, [pageCount, ensurePageInRange])

  return (
    <>
      <PageHeader />
      <Main className='flex flex-1 flex-col gap-4 sm:gap-6'>
        <div className='flex flex-wrap items-end justify-between gap-2'>
          <div>
            <h2 className='text-2xl font-bold tracking-tight'>Órdenes</h2>
            <p className='text-muted-foreground'>
              Datos leídos de Oracle (tabla ORDERS) a través de la API NestJS.
            </p>
          </div>
          <Button asChild>
            <Link to='/ordenes/nueva'>
              <FilePlus2 /> Nueva orden
            </Link>
          </Button>
        </div>

        {error && (
          <Alert variant='destructive'>
            <AlertTitle>{describeError(error).title}</AlertTitle>
            <AlertDescription>{describeError(error).original}</AlertDescription>
          </Alert>
        )}

        <div className='flex flex-1 flex-col gap-4'>
          <DataTableToolbar
            table={table}
            searchPlaceholder='Nº de orden, cliente, empleado o mesa'
            filters={[
              {
                columnId: 'statues',
                title: 'Estado',
                options: options(STATUS_LABELS),
              },
              {
                columnId: 'orderType',
                title: 'Tipo',
                options: options(ORDER_TYPE_LABELS),
              },
            ]}
          />
          <div className='overflow-hidden rounded-md border'>
            <Table className='min-w-xl'>
              <TableHeader>
                {table.getHeaderGroups().map((hg) => (
                  <TableRow key={hg.id}>
                    {hg.headers.map((h) => (
                      <TableHead key={h.id}>
                        {h.isPlaceholder
                          ? null
                          : flexRender(
                              h.column.columnDef.header,
                              h.getContext()
                            )}
                      </TableHead>
                    ))}
                  </TableRow>
                ))}
              </TableHeader>
              <TableBody>
                {isLoading ? (
                  <TableRow>
                    <TableCell colSpan={columns.length}>
                      <Skeleton className='h-8 w-full' />
                    </TableCell>
                  </TableRow>
                ) : table.getRowModel().rows.length ? (
                  table.getRowModel().rows.map((row) => (
                    <TableRow
                      key={row.id}
                      className='cursor-pointer'
                      onClick={() =>
                        navigate({
                          to: '/ordenes/$orderId',
                          params: { orderId: row.original.orderId },
                        })
                      }
                    >
                      {row.getVisibleCells().map((cell) => (
                        <TableCell key={cell.id}>
                          {flexRender(
                            cell.column.columnDef.cell,
                            cell.getContext()
                          )}
                        </TableCell>
                      ))}
                    </TableRow>
                  ))
                ) : (
                  <TableRow>
                    <TableCell
                      colSpan={columns.length}
                      className='h-24 text-center'
                    >
                      Sin resultados.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
          <DataTablePagination table={table} className='mt-auto' />
        </div>
      </Main>
    </>
  )
}

import '@tanstack/react-table'

declare module '@tanstack/react-table' {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  interface ColumnMeta<TData, TValue> {
    /** Título visible (menú «Columnas»). */
    title?: string
    className?: string // apply to both th and td
    tdClassName?: string
    thClassName?: string
  }
}

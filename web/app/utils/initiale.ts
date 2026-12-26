/** La lettre de la pastille du compte. */
export const initiale = (c: { email?: string | null, name: string }) => ((c.email || c.name).match(/[\p{L}\d]/u)?.[0] ?? 'T').toUpperCase()

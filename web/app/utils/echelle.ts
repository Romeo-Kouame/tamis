/* Des graduations rondes qui restent dans les données, là où « graduer » les dépasse : ici, le cadre s'arrête aux valeurs. */
export function crans(min: number, max: number, nombre = 5): number[] {
  if (!(max > min)) return [min]
  const p = 10 ** (Math.floor(Math.log10((max - min) / nombre)) - 1)
  for (const k of [1, 2, 5, 10, 20, 50, 100, 200, 500]) {
    const pas = k * p, i0 = Math.ceil(min / pas - 1e-9), i1 = Math.floor(max / pas + 1e-9)
    if (i1 - i0 < nombre) return Array.from({ length: i1 - i0 + 1 }, (_, i) => Number(((i0 + i) * pas).toPrecision(12)) + 0)
  }
  return [min, max]
}

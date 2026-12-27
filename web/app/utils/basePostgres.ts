/* Se relier à une base PostgreSQL. L'adresse que donnent Neon, Supabase ou Railway remplit tout le formulaire d'un coup. */
export interface AccesBase { host: string, port: number, database: string, user: string, password: string }
export interface TableBase { schema: string, name: string, view: boolean, rows: number, columns: { name: string, type: string }[] }
export interface TablesBase { tables: TableBase[], more: boolean, can_write: boolean }

/** « postgresql://utilisateur:mot@serveur:5432/base?sslmode=require ». Rien si ce n'en est pas une. */
export function lireAdresseBase(texte: string): AccesBase | null {
  const net = texte.trim().replace(/^psql\s+/, '').replace(/^(['"])(.*)\1$/, '$2')
  if (!/^postgres(ql)?:\/\//i.test(net)) return null
  try {
    const u = new URL(net.replace(/^postgres(ql)?:/i, 'http:'))
    if (!u.hostname) return null
    // Le port 80 disparaît d'une adresse « http » ; il n'existe pas pour une base.
    return { host: u.hostname.replace(/^\[|\]$/g, ''), port: Number(u.port) || 5432, database: decodeURIComponent(u.pathname.slice(1)) || 'postgres', user: decodeURIComponent(u.username), password: decodeURIComponent(u.password) }
  }
  catch {
    return null
  }
}

/** De quoi créer un compte qui ne peut que lire. Le mot de passe est à choisir par la personne : Tamis ne le voit pas ici. */
export const compteLecture = (base = 'ma_base', schema = 'public') => {
  const citer = (nom: string) => /^[a-z_][a-z0-9_]*$/.test(nom) ? nom : `"${nom.replaceAll('"', '""')}"`
  return [
    'CREATE ROLE lecture_tamis LOGIN PASSWORD \'choisissez-un-mot-de-passe\';',
    `GRANT CONNECT ON DATABASE ${citer(base)} TO lecture_tamis;`,
    `GRANT USAGE ON SCHEMA ${citer(schema)} TO lecture_tamis;`,
    `GRANT SELECT ON ALL TABLES IN SCHEMA ${citer(schema)} TO lecture_tamis;`,
  ].join('\n')
}

/** Une adresse interne seulement : jamais un autre site. */
export const adresseInterne = (v: unknown, defaut = '/analyses') => typeof v === 'string' && /^\/(?![/\\\s])/.test(v) ? v : defaut

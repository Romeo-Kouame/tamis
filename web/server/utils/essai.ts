import type { H3Event } from 'h3'

export const sessionEssai = (event: H3Event) =>
  useSession<{ ouverte?: boolean }>(event, {
    name: 'tamis-essai',
    password: useRuntimeConfig(event).sessionPassword,
    maxAge: 15 * 60,
    cookie: { httpOnly: true, secure: true, sameSite: 'strict', path: '/api/essai' },
  })

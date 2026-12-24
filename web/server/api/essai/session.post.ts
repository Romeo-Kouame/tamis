export default defineEventHandler(async (event) => {
  const session = await sessionEssai(event)
  await session.update({ ouverte: true })
  return { ouverte: true }
})

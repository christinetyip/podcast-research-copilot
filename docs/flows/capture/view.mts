const tag = (x: object) => Object.keys(x)[0]
export const title = "Save a post"
export const state = (v: any) => v.received ? "Saved" : v.ackPending ? "Waiting for receipt" : v.committed ? "Retry after commit" : v.inTransit ? "Sending" : v.queued ? "Queued on Mac" : v.failure ? "Storage error" : tag(v.screen)
export const step = (a: string) => a === "Done" ? null : a.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()

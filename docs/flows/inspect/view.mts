const tag = (x: object) => Object.keys(x)[0]
export const title = "Inspect a post"
export const state = (v: any) => tag(v.screen) !== "Panel" ? tag(v.screen) : v.failed ? "Request failed" : tag(v.shown) !== "Neither" ? "Showing "+tag(v.shown) : !v.online ? "Offline" : "Loading "+tag(v.target)
export const step = (a: string) => a === "Done" ? null : a.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()

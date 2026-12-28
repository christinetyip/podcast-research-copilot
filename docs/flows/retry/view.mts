const tag = (x: object) => Object.keys(x)[0]
export const title = "Keep question and offer retry"
export const state = (v: any) => tag(v.screen)==="Waiting" ? (v.examined ? "Original examined" : "Searching") : tag(v.screen)==="Answer" && v.partial ? "Partial answer" : tag(v.screen)
export const step = (a: string) => a.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()

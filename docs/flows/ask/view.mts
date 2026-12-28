const tag = (x: object) => Object.keys(x)[0]
export const title = "Ask Flint"
export const state = (v: any) => v.outsideRead ? "Out-of-scope read" : v.citesMaya && !v.mayaExists ? "Deleted source shown" : v.citesMaya && !v.saved && tag(v.scope)==="SavedOnly" ? "Unsaved source shown" : tag(v.screen)==="Waiting" ? (v.examined ? "Original examined" : "Searching") : tag(v.screen)==="Answer" && v.partial ? "Partial answer" : tag(v.screen)
export const step = (a: string) => a === "Done" ? null : a.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()

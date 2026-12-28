const tag = (x: object) => Object.keys(x)[0]
export const title = "Manage a source"
export const state = (v: any) => tag(v.screen) !== "Detail" ? tag(v.screen) : v.edited ? "Corrected" : !v.saved ? "Unbookmarked" : v.note ? "Annotated" : tag(v.worker) !== "Absent" ? "Processing" : "Saved post"
export const step = (a: string) => a === "Done" ? null : a.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()

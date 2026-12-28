export const title = "Switching between live inference and replay"
export const state = (v: any) => Object.keys(v.shown)[0] + (Object.keys(v.job)[0] === "Obsolete" ? " · old reply pending" : "")
export const step = (a: string) => a.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()

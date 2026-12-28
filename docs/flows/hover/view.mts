export const title="Intentional hover"
export const state=(v:any)=>{const k=Object.keys(v.s.screen)[0];return ({Saving:"Saving…",Analyzing:"Saved · Analyzing…",Ready:"✓ Saved",Cached:"✓ Previously saved",Pending:"Saved · Analysis pending",Failed:"Couldn’t save"} as Record<string,string>)[k]||k}
export const step=(a:string)=>a

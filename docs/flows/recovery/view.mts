export const title="Save and recover"
// Keep the injected failure loop distinct for short and full observations.
export const state=(v:any)=>v.s.screen==="Failed"
  ? "Failed "+(v.s.body===1?"short":"full")+(v.s.online?" online":" offline")
  : v.s.screen
export const step=(a:string)=>({IntentionalSave:"Save",ConnectionFailure:"Offline",Claim:"Analyze",Reply:"Result"} as Record<string,string>)[a] || a

export const title = "Ask Flint - Save an answer"
export const state = (v:any) => {
 const screen=Object.keys(v.s.screen)[0]
 if(v.s.missing && screen==="Read")return "Saved answer - source unavailable"
 if(v.s.missing && screen==="ListView")return "Saved answers - source unavailable"
 return ({Read:"Saved answer",Failed:"Save failed",ListView:"Saved answers",EmptyView:"No saved answers",Offline:"Unavailable",Lost:"Source removed"} as Record<string,string>)[screen]||screen
}
export const step = (a:string) => ({Save:"Save answer",Retry:"Retry save",Fetch:"Read history",Acknowledge:"Save confirmed",Reject:"Save failed",LostReceipt:"Receipt missing",DeleteSource:"Source removed",ExpireSource:"Source removed",Disconnect:"Offline",Quit:"Close",Open:"Open answer",Remove:"Remove answer"} as Record<string,string>)[a]||a

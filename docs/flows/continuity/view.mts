export const title="The same post across views"
export const state=(v:any)=>v.s.screen
export const step=(a:string)=>({MoveOntoText:"Hover",BodyChanges:"Edit",PreviewTimer:"0.5 s",SaveTimer:"1.5 s",Shortcut:"Option + X"} as Record<string,string>)[a] || a

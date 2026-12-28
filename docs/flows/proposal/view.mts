export const title = "A saved post gets a podcast decision"
export const state = ({s}:any) => {
  if(s.rev!==1 && s.published) return "Late reply published"
  if(s.rev===1 && !s.saved) return "Lost original"
  if(s.calls>2) return "Exceeded retry budget"
  if(s.rev!==1) return s.rev===0 ? "Removed" : "Superseded"
  if(s.phase==="request") return s.hints ? "Analyze with suggestions" : "Analyze without suggestions"
  if(s.phase==="check") return (s.hints ? "Check" : "Recheck")+" · "+s.reply
  if(s.phase==="retry") return "Discard copied question"
  if(s.phase==="ready") return "Ready · "+s.published
  return "Saved · analysis failed"
}
export const step = (a:string) => ({Replace:"Edit or remove", Reply:"Flint replies",
  Check:"Validate", Retry:"Retry once", Rest:"Done"} as Record<string,string>)[a] || a

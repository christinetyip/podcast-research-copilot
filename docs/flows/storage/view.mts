export const title = "Recover a saved post"
// Only counterexample runs can enter a stopped state. Distinguish the
// revision, remaining work and disk status so a dead worker cannot appear
// to take a live worker's transition out of a terminal loop.
const label=({s}:any) => !s.saved ? "Removed" :
  s.result && s.indexed ? "Ready" :
  s.result ? "Analysis ready" : s.indexed ? "Indexed" : "Saved"
export const step = (a:string) => ({
  Edit:"Update post", Delete:"Remove", Finish:"Publish analysis", StoreIndex:"Index",
  AnalysisFault:"Analysis write blocked", IndexFault:"Index write blocked",
  WakeA:"Retry analysis", WakeI:"Retry indexing"
} as Record<string,string>)[a] || a

export const state=(v:any)=>{
  const s=v.s;
  if(s.analysis!=="stopped" && s.indexer!=="stopped") return label(v)
  return [label(v),s.analysis==="stopped"?"analysis stopped":"index stopped",
    s.writable?"writable":"full","v"+s.rev,"claim "+s.claim,"vector "+s.vector,
    s.analysis,s.indexer].join(" · ")
}

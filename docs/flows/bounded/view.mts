const tag = (x: object) => Object.keys(x)[0]
export const title = "Ask Flint · One retry, one deadline"
export const state = (v: any) => {
 const screen=tag(v.screen)
 if(screen==="Waiting") return v.restarts ? "Rechecking" : "Investigating"
 if(screen==="Answer") return v.partial ? "Partial answer" : "Answer"
 if(screen==="Stopped") return "Explanation and next step"
 return screen
}
export const step = (a: string) => ({
  TheOldReplyArrives:"ignore late reply",TheClockTicks:"time advances",
  AnotherTabDeletesMaya:"sources change",AnotherTabUnbookmarksMaya:"sources change",
  AnotherTabBookmarksMaya:"sources change",MayaCorrectsHerTest:"sources change",
  LeoCorrectsHisTest:"sources change",AnUnrelatedPostArrives:"unrelated post",
  FlintReadsLeo:"read",FlintReadsMaya:"read",YouNarrowScope:"change scope",
  YouWidenScope:"change scope",TheToolFails:"tool fails",TheReplyArrives:"reply arrives",
  YouAsk:"ask",YouReturn:"return",YouOpenAsk:"open"
} as Record<string,string>)[a] || a

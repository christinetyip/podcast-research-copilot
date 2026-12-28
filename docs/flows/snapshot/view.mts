const tag = (x: object) => Object.keys(x)[0]
export const title = "Ask Flint · As of Proceed"
export const state = (v: any) => {
 const screen=tag(v.screen)
 if(screen==="Waiting") return v.examined ? "Reviewing originals" : "Investigating"
 if(screen==="Answer") return v.partial ? "Partial answer" : "Answer"
 if(screen==="Stopped") return tag(v.reason)==="Deleted" ? "Source removed" : "Explanation and next step"
 return screen
}
export const step = (a: string) => ({
  LateReply:"ignore late reply",ClockTicks:"time advances",DeleteMaya:"delete",DeleteLeo:"delete",
  MayaBookmarkChanges:"archive updates",MayaCorrection:"archive updates",LeoArrives:"archive updates",
  ReadLeo:"read",ReadMaya:"read",YouNarrowScope:"change scope",YouWidenScope:"change scope",
  ToolFails:"tool fails",ReplyArrives:"reply arrives",YouProceed:"proceed",YouStop:"stop",
  YouClose:"close",YouOpenAsk:"open"
} as Record<string,string>)[a] || a

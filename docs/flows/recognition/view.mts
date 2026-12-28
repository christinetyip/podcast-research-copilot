export const title = "Before a post is saved"
export const state = (v:any) => v.s.screen
export const step = (a:string) => ({
  MoveOntoText:"Move onto text", OptionX:"Option + X", Escape:"Esc to cancel",
  Navigate:"Navigate", Scroll:"Scroll", ReplaceCard:"Card changes", HintEnds:"Dismiss",
  PreviewTimer:"Preview", SaveTimer:"Inspect", LateCallback:"Ignore stale timer"
} as Record<string,string>)[a] || a

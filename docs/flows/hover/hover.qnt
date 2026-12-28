module hover {
  type Screen = Feed | Countdown | Saving | Analyzing | Ready | Cached | Pending | Failed
  type Job = Idle | Running | Staged | Late | Normal
  type State = { screen: Screen, job:Job, target:int, owner:int, stored:int, result:int, keep:bool, notes:bool, intent:bool, deleted:bool, busy:bool, jumped:bool, writes:int, runs:int }
  var s:State
  pure def controls(x:Screen):Set[str] =
    if(x==Feed) Set() else if(x==Countdown) Set("Esc to cancel") else
    if(x==Failed) Set("Retry","Close") else if(x==Saving) Set("Close")
    else Set("Original post","Remove","Open archive","Close")
  def shows(c:str):bool = controls(s.screen).contains(c)
  pure def start(kept:bool):State = {screen:Feed,job:Idle,target:1,owner:0,stored:if(kept) 1 else 0,result:0,keep:kept,notes:kept,intent:false,deleted:false,busy:false,jumped:false,writes:0,runs:0}
  action init = any {s'=start(false),s'=start(true)}
  action Hover = all {s.screen==Feed,not(s.intent),not(s.deleted),s'={...s,screen:Countdown}}
  action Busy = all {not(s.busy),s'={...s,busy:true}}
  action Free = all {s.busy,s'={...s,busy:false}}
  action HalfSecond = all {s.screen==Countdown,not(s.busy),s.job==Idle,s.stored==0,s.runs==0,
    s'={...s,job:Running,owner:s.target,runs:s.runs+1,jumped:s.busy or s.intent}}
  pure def discard(x:State):State = {...x,runs:0,job:if(x.job==Running) Late else Idle,screen:Feed}
  action Cancel = all {shows("Esc to cancel"),s'=discard(s)}
  action ChangeSource = all {s.screen==Countdown,s.target<3,not(s.keep),s'={...discard(s),target:s.target+1}}
  action Commit = all {s.screen==Countdown,s'={...s,intent:true,screen:Saving}}
  action Shortcut = all {s.screen.in(Set(Feed,Countdown)),not(s.intent),not(s.deleted),s'={...s,intent:true,screen:Saving}}
  action Reject = all {s.screen==Saving,s'={...s,screen:Failed}}
  action Retry = all {shows("Retry"),s'={...s,screen:Saving}}
  action Persist = all {s.screen==Saving,s.stored==0,not(s.deleted),
    s'={...s,stored:s.target,writes:s.writes+1,result:if(s.job==Staged and s.owner==s.target) s.owner else 0}}
  action Receipt = all {s.screen==Saving,s.stored==s.target,
    s'={...s,screen:if(s.keep) Cached else if(s.result>0) Ready else Analyzing}}
  action NormalRun = all {s.stored==s.target,not(s.keep),s.result==0,s.job==Idle,not(s.busy),
    s'={...s,job:Normal,owner:s.target,runs:s.runs+1}}
  action Finish = all {s.job.in(Set(Running,Normal)),s'={...s,job:Staged,
    result:if(s.stored==s.owner and not(s.deleted)) s.owner else 0,screen:if(s.screen==Analyzing) Ready else s.screen}}
  action LateReply = all {s.job==Late,s'={...s,job:Idle}}
  action Offline = all {s.screen==Analyzing,s'={...s,job:Staged,screen:Pending}}
  action Delete = all {s.stored>0, s'={...s,screen:Feed,stored:0,result:0,deleted:true,notes:false,
    job:if(s.job.in(Set(Running,Normal))) Late else Idle}}
  action Close = all {shows("Close"),s'={...s,screen:Feed}}
  action Wait = s'=s
  action step = any {Hover,Busy,Free,HalfSecond,Cancel,ChangeSource,Commit,Shortcut,Reject,Retry,Persist,Receipt,NormalRun,Finish,LateReply,Offline,Delete,Close,Wait}
  /// Leaving before commitment creates no archive row.
  val Cancelled = (not(s.intent) and not(s.keep)) implies s.stored==0
  /// A cancelled preview preserves an existing entry and its edits.
  val Preserved = (s.keep and not(s.deleted)) implies (s.stored==1 and s.notes)
  /// Provisional analysis never enters the shared archive.
  val Isolated = s.result>0 implies s.intent and s.stored>0
  /// An answer belongs to the committed source version.
  val Identity = s.result==0 or (s.result==s.target and s.result==s.stored)
  /// The shortcut reuses the active run and writes at most once.
  val Single = s.writes<=1 and s.runs<=1
  /// Late replies cannot bring back a removed source.
  val Removed = s.deleted implies s.stored==0 and s.result==0
  /// Seeing saved means the local write was confirmed.
  val Confirmed = shows("Open archive") implies s.stored==s.target and s.intent
  /// Speculation never starts ahead of waiting work.
  val Priority = not(s.jumped)
}

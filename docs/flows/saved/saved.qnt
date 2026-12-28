module saved {
  type Screen = Answer | Saving | Failed | Unconfirmed | ListView | Read | EmptyView | Offline | Lost | Archive
  type Job = Idle | Writing | Written
  type State = { screen: Screen, job: Job, authorized: bool, rows: int, runs: int, source: bool, closed: bool, confirmed: bool, missing: bool, wasStored: bool, removed: bool }
  var s: State
  pure def controls(x: Screen): Set[str] = match x {
    | Answer => Set("Save answer","Close without saving")
    | Saving => Set("Close")
    | Failed => Set("Close without saving","Retry save")
    | Unconfirmed => Set("Close","Check saved answers")
    | ListView => Set("Close","Open answer")
    | Read => Set("Back","Remove answer")
    | EmptyView => Set("Close")
    | Offline => Set("Close","Try again")
    | Lost => Set("Close")
    | Archive => Set("Saved answers")
  }
  def shows(c: str): bool = c.in(controls(s.screen))
  action init = s' = {screen:Answer, job:Idle, authorized:false, rows:0, runs:1, source:true, closed:false, confirmed:false,missing:false, wasStored:false, removed:false}
  action Save = all { shows("Save answer"), s'={...s, screen:Saving, job:Writing, authorized:true} }
  action Retry = all { shows("Retry save"), s'={...s, screen:Saving, job:Writing} }
  action Commit = all { s.job==Writing, s'={...s, job:Written, missing:not(s.source),wasStored:true, rows:if(s.rows==0) 1 else s.rows} }
  action Acknowledge = all { s.job==Written, s'={...s, job:Idle, screen:if(s.screen==Saving) ListView else s.screen, confirmed:s.rows==1} }
  action Reject = all { s.job==Writing, s'={...s, job:Idle, screen:if(s.screen==Saving) (if(s.source) Failed else Lost) else s.screen} }
  action LostReceipt = all { s.screen==Saving, s'={...s, screen:Unconfirmed} }
  action Close = all { shows("Close") or shows("Close without saving"), s'={...s,screen:Archive,closed:true} }
  action Quit = all { s.screen!=Archive, s'={...s,screen:Archive,closed:true} }
  val lookup = shows("Saved answers") or shows("Check saved answers") or shows("Try again") or shows("Back")
  action Fetch = all { lookup, s'={...s,screen: if(s.rows==1) ListView else EmptyView, confirmed:s.rows==1,closed:false} }
  action Disconnect = all { lookup, s'={...s,screen:Offline,closed:false} }
  action Open = all { shows("Open answer"), s'={...s,screen:Read} }
  action Remove = all { shows("Remove answer"), s'={...s,screen:EmptyView,rows:0,confirmed:false,removed:true,missing:false} }
  pure def invalidate(x: State): State = { ...x, source:false,missing:x.rows==1,
    screen:if(x.screen.in(Set(Answer, Failed))) Lost else x.screen }
  action DeleteSource = all {s.source, s'=invalidate(s)}
  action ExpireSource = all {s.source, s'=invalidate(s)}
  action step = any { Save, Retry, Commit, Acknowledge, Reject, LostReceipt, Close, Quit, Fetch, Disconnect, Open, Remove, DeleteSource, ExpireSource }
  /// Only Save answer creates history.
  val Explicit = s.rows>0 implies s.authorized
  /// Saving never reruns Flint or creates duplicates.
  val Single = s.runs==1 and s.rows<=1
  /// Success requires confirmation and failure leaves a recovery action.
  val Honest = and {s.screen.in(Set(ListView,Read)) implies (s.confirmed and s.rows==1),
    s.screen==Failed implies shows("Retry save"), s.screen==Unconfirmed implies shows("Check saved answers")}
  /// Deletion or expiry preserves the saved answer with an unavailable source warning.
  val Tagged = and { (s.wasStored and not(s.removed)) implies s.rows==1, s.missing == (s.rows==1 and not(s.source)) }
  /// A late reply cannot reopen a closed window.
  val StayClosed = s.closed implies s.screen==Archive
}

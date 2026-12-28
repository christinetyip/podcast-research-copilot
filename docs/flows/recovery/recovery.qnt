module recovery {
  // One source, two observed lengths, and the single inference slot. The
  // worker can still own an obsolete claim after expansion or deletion.
  type State = {screen:str, body:int, best:int, rev:int, claim:int, result:int, online:bool, intent:bool}
  var s:State
  pure def empty(up:bool):State = {screen:"Feed",body:0,best:0,rev:0,claim:0,result:0,online:up,intent:false}
  action init = any {s'=empty(true),s'=empty(false)}
  val waiting = s.screen=="Saved" or s.screen=="Waiting"
  // Only equality with the outstanding claim matters. Pick the other version.
  val nextRev = if(s.claim==1) 2 else 1
  action IntentionalSave = {
    nondet observed = Set(1,2).oneOf()
    val expand = observed>s.body
    all {observed>0,s'={...s,intent:true,body:if(expand) observed else s.body,
        best:if(observed>s.best) observed else s.best,rev:if(expand) nextRev else s.rev,
        result:if(expand) 0 else s.result,screen:if(expand) "Saved" else s.screen}}
  }
  action Remove = all {
    s.body>0, s'={...empty(s.online),claim:s.claim}
  }
  action Claim = all {waiting,s.claim==0,s'={...s,claim:s.rev,screen:"Analyzing"}}
  action Reply = all {s.claim!=0,s.online,
    s'=if(s.claim==s.rev) {...s,screen:"Ready",result:s.claim,claim:0} else {...s,claim:0}}
  action ConnectionFailure = all {s.claim!=0,not(s.online),
    s'={...s,claim:0,screen:if(s.claim==s.rev) "Waiting" else s.screen}}
  action Disconnect = all {s.online,s'={...s,online:false}}
  action Reconnect = all {not(s.online),s'={...s,online:true}}
  action step = any {IntentionalSave,Remove,Claim,Reply,ConnectionFailure,Disconnect,Reconnect}
  /// 10. A shorter observation cannot overwrite the expanded original.
  val LongestBody = s.body==s.best
  /// 11. Removing and recapturing never publishes analysis from the old generation.
  val FreshResults = s.screen=="Ready" implies s.body>0 and s.result==s.rev
  /// 13. Intentional saves remain available during an outage.
  val SavedOffline = s.intent implies s.body>0 and s.screen!="Feed"
  /// 13. Once service stays available, the worker resumes pending analysis automatically.
  temporal Resumes = (weakFair(Claim,s) and weakFair(Reply,s)) implies
    always((s.intent and s.online) implies eventually(s.screen=="Ready" or not(s.intent) or not(s.online)))
}

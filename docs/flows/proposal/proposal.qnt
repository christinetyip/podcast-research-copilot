module proposal {
  // One uninterrupted analysis of a saved revision. A matching promoted
  // preview may supply its first reply. Replies are adversarial, even
  // without suggestions. The original shortlist remains a validation input.
  type State = {phase:str, rev:int, calls:int, hints:bool, reply:str,
    first:str, published:str, saved:bool}
  var s:State
  action init = s'={phase:"request",rev:1,calls:1,hints:true,
    reply:"",first:"",published:"",saved:true}
  action Reply = {
    nondet r = Set("novel","linked","background","echo","invalid").oneOf()
    all {s.phase=="request",r!="linked" or s.hints,
      s'={...s,phase:"check",reply:r,first:if(s.calls==1) r else s.first}}
  }
  val usable = Set("novel","linked","background").contains(s.reply)
  action Check = all {s.phase=="check",
    s'=if(s.rev!=1) {...s,phase:"retired"}
       else if(usable) {...s,phase:"ready",published:s.reply}
       else if(s.reply=="echo" and s.calls==1) {...s,phase:"retry"}
       else {...s,phase:"failed"}}
  action Retry = all {s.phase=="retry",s.rev==1,
    s'={...s,phase:"request",calls:s.calls+1,hints:false,reply:""}}
  // A removed source or expanded post invalidates this claim. The replacement
  // gets its own run. An already dispatched reply may still arrive.
  action Replace = {
    nondet v = Set(0,2).oneOf()
    all {s.rev==1,s'={...s,rev:v,saved:v==2,published:"",
      phase:if(s.phase=="request" or s.phase=="check") s.phase else "retired"}}
  }
  val terminal = Set("retired","ready","failed").contains(s.phase)
  action Rest = all {terminal,s'=s}
  action step = any {Reply,Check,Retry,Replace,Rest}

  /// A copied question cannot end a current save on the first attempt.
  val RecoverEcho = (s.rev==1 and s.first=="echo" and s.calls==1)
    implies Set("check","retry").contains(s.phase)
  /// Retry once, only for a copied question, without supplying any pitch suggestions.
  val BoundedRetry = s.calls==1 or (s.calls==2 and s.first=="echo" and not(s.hints))
  /// A copied or invalid answer never becomes a pitch or a background decision.
  val VerifiedOnly = (s.phase=="ready" implies usable and s.published==s.reply)
    and (s.phase!="ready" implies s.published=="")
  /// A valid answer, including background, must be shown as completed.
  val UseValid = (s.rev==1 and terminal) implies
    s.phase==(if(usable) "ready" else "failed")
  /// Failure preserves the original. No late reply can publish to an edited or deleted source.
  val Preserve = (s.saved==(s.rev!=0)) and (s.rev!=1 implies s.published=="")
  /// If the worker runs and requests return, analysis ends even if both replies are unusable.
  temporal Settles = (weakFair(Reply,s) and weakFair(Check,s) and weakFair(Retry,s))
    implies eventually(terminal)
}

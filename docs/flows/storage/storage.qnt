module storage {
  // One committed post. Versions 1 and 2, then terminal deletion (0).
  // Analysis and indexing run independently. A completed calculation may
  // still be waiting for its own database write after the other succeeds.
  type State = {rev:int, saved:bool, writable:bool, claim:int, vector:int,
    result:int, indexed:int, analysis:str, indexer:str}
  var s:State
  action init = s'={rev:1,saved:true,writable:true,claim:0,vector:0,result:0,
    indexed:0,analysis:"work",indexer:"work"}
  action Fill = all {s.writable,s'={...s,writable:false}}
  action Free = all {not(s.writable),s'={...s,writable:true}}
  action Edit = all {s.writable,s.rev==1,s'={...s,rev:2,result:0,indexed:0}}
  action Delete = all {s.writable,s.saved,s'={...s,rev:0,saved:false,result:0,indexed:0}}
  val needA = s.claim!=0 or (s.saved and s.result==0)
  val needI = s.vector!=0 or (s.saved and s.indexed==0)
  // Fault before claim/read or while publishing a completed result.
  action AnalysisFault = all {not(s.writable),needA,s.analysis=="work",
    s'={...s,analysis:"retry"}}
  action IndexFault = all {not(s.writable),needI,s.indexer=="work",
    s'={...s,indexer:"retry"}}
  action WakeA = all {s.analysis=="retry",s'={...s,analysis:"work"}}
  action WakeI = all {s.indexer=="retry",s'={...s,indexer:"work"}}
  action Claim = all {s.writable,needA,s.analysis=="work",s.claim==0,
    s'={...s,claim:s.rev}}
  action Read = all {s.writable,needI,s.indexer=="work",s.vector==0,
    s'={...s,vector:s.rev}}
  action Finish = all {s.writable,s.claim!=0,s.analysis=="work",
    s'={...s,claim:0,result:if(s.rev==s.claim) s.claim else s.result}}
  action StoreIndex = all {s.writable,s.vector!=0,s.indexer=="work",
    s'={...s,vector:0,indexed:if(s.rev==s.vector) s.vector else s.indexed}}
  action step = any {Fill,Free,Edit,Delete,AnalysisFault,IndexFault,
    WakeA,WakeI,Claim,Read,Finish,StoreIndex}

  /// A confirmed save survives a storage outage until explicit removal.
  val Retained = s.saved == (s.rev!=0)
  /// Neither late worker may restore a removed post or publish a stale version.
  val CurrentOnly = (s.result==0 or s.result==s.rev) and (s.indexed==0 or s.indexed==s.rev)
  /// Once storage stays writable and processing is available, both workers
  /// catch up automatically without another hover or restarting Chrome.
  temporal CatchesUp = (eventually(always(s.writable)) and
    weakFair(WakeA,s) and weakFair(WakeI,s) and weakFair(Claim,s) and
    weakFair(Read,s) and weakFair(Finish,s) and weakFair(StoreIndex,s)) implies
    always(eventually(not(s.saved) or (s.indexed==s.rev and s.result==s.rev)))
}

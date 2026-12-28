-------------------------- MODULE Editorial --------------------------
EXTENDS Naturals, FiniteSets
VARIABLES saved, version, job, links, dismissed, queued, notes, written, changed
vars == <<saved,version,job,links,dismissed,queued,notes,written,changed>>
Sources == {1,2}
Init == /\ saved = {} /\ version = [i \in Sources |-> 0]
        /\ job = [i \in Sources |-> 0] /\ links = {}
        /\ dismissed=FALSE /\ queued=FALSE /\ notes = 0 /\ written = 0 /\ changed=FALSE
Capture(i) == /\ i \notin saved /\ version[i] < 2
              /\ saved' = saved \cup {i}
              /\ version' = [version EXCEPT ![i]=@+1]
              /\ UNCHANGED <<job,links,dismissed,queued,notes,written,changed>>
Begin(i) == /\ i \in saved /\ job[i]=0
            /\ job' = [job EXCEPT ![i]=version[i]]
            /\ UNCHANGED <<saved,version,links,dismissed,queued,notes,written,changed>>
Remove(i) == /\ i \in saved /\ saved'=saved \ {i}
             /\ links'={x \in links : x[1] # i}
             /\ changed'=(changed \/ (queued /\ links'#links))
             /\ UNCHANGED <<version,job,dismissed,queued,notes,written>>
Finish(i,a) == LET valid == i \in saved /\ job[i]=version[i]
                   eligible == a="creates" \/ (a \in {"strengthens","challenges"} /\ links#{})
                   dest == IF links={} THEN i ELSE CHOOSE x \in Sources : \E l \in links : l[3]=x
                   entry == <<i,job[i],dest>>
               IN /\ job[i]#0 /\ job'=[job EXCEPT ![i]=0]
                  /\ links'=IF valid /\ eligible THEN links \cup {entry} ELSE links
                  /\ changed'=(changed \/ (queued /\ links'#links))
                  /\ UNCHANGED <<saved,version,dismissed,queued,notes,written>>
Queue == /\ links#{} /\ ~queued /\ queued'=TRUE
         /\ UNCHANGED <<saved,version,job,links,dismissed,notes,written,changed>>
Edit == /\ queued /\ written<2 /\ written'=written+1 /\ notes'=written'
        /\ UNCHANGED <<saved,version,job,links,dismissed,queued,changed>>
Dismiss == /\ ~dismissed /\ dismissed'=TRUE
           /\ UNCHANGED <<saved,version,job,links,queued,notes,written,changed>>
Next == Queue \/ Edit \/ Dismiss \/ (\E i \in Sources : Capture(i) \/ Begin(i) \/ Remove(i)
          \/ (\E a \in {"creates","strengthens","challenges","background","irrelevant"}:Finish(i,a))) \/ UNCHANGED vars
OnlyCurrent == \A l \in links : l[1] \in saved /\ l[2]=version[l[1]]
OneQuestion == Cardinality({l[3] : l \in links}) <= 1
SingleCredit == Cardinality({l[1]: l \in links}) = Cardinality(links)
EditsSurvive == notes=written
UpdateFlag == [][queued /\ links#links' => changed']_vars
NoRevival == [][dismissed => dismissed']_vars
=====================================================================

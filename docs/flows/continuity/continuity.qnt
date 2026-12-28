module continuity {
  // One independently identified, verified public post. The recognition
  // model covers eligibility. The position here is the source under the mouse.
  pure val views = Set("Home","Following","Trending","Search","Profile","Standalone","Embedded")
  pure def resolve(p:str):str =
    if(p=="Embedded") "Inner" else if(p=="Following") "Original" else "Post"
  pure def selects(p:str,t:str):bool =
    if(p.in(Set("Home","Search","Trending","Standalone","Profile"))) t=="Post"
    else if(p=="Following") t=="Original" else t=="Inner"
  type State = {page:str, screen:str, target:str, edited:bool, observed:bool, oldTab:bool, history:bool, event:str}
  var s:State
  pure def fresh(p:str):State =
    {page:p,screen:"Feed",target:"None",edited:false,observed:false,oldTab:false,history:false,event:"Idle"}
  pure def controls(x:str):Set[str] =
    if(x=="Countdown" or x=="Preview") Set("Esc to cancel") else Set()
  val running = controls(s.screen).contains("Esc to cancel")
  action init = {
    nondet p = views.oneOf()
    s'=fresh(p)
  }
  action MoveOntoText = all {
    not(running),
    s'={...s,event:"Move",screen:if(s.oldTab) "Refresh this tab" else "Countdown",
      target:if(s.oldTab) "None" else resolve(s.page),observed:s.edited}
  }
  action Back = {
    nondet p = views.oneOf()
    all {p.in(views),s'={...fresh(p),history:true,oldTab:s.oldTab,event:"Back"}}
  }
  action Forward = {
    nondet p = views.oneOf()
    all {p.in(views),s'={...fresh(p),history:true,oldTab:s.oldTab,event:"Forward"}}
  }
  action BodyChanges = all {
    running, s'={...s,edited:not(s.edited),observed:not(s.edited),screen:"Countdown",event:"Change"}
  }
  action PreviewTimer = all {
    s.screen=="Countdown",s'={...s,event:"Preview",screen:"Preview"}
  }
  action SaveTimer = all {
    s.screen=="Preview",s'={...s,event:"Save",screen:"Feed"}
  }
  action Shortcut = all {s.page.in(views),s'={...s,event:"Shortcut",observed:s.edited,
    target:if(s.oldTab) "None" else resolve(s.page),screen:if(s.oldTab) "Refresh this tab" else "Feed"}}
  action Cancel = all {running,s'={...s,event:"Cancel",screen:"Feed",target:"None"}}
  action Update = all {not(s.oldTab),s'={...fresh(s.page),oldTab:true,event:"Update"}}
  action Reload = all {s.page.in(views),s'=fresh(s.page)}
  action step = any {MoveOntoText,Back,Forward,BodyChanges,PreviewTimer,SaveTimer,Shortcut,Cancel,Update,Reload}

  /// 6. The same public post works wherever it appears.
  val SamePost = (not(s.oldTab) and s.event.in(Set("Move","Preview","Save","Shortcut"))) implies
    selects(s.page,s.target) and (s.event=="Move" implies running)
  /// 8. Back or Forward restores hover without reloading a current extension.
  val HistoryRestores = (s.history and not(s.oldTab) and s.event=="Move") implies s.screen=="Countdown"
  /// 9. An edit on the same eligible post restarts the full countdown against the updated body.
  val RestartOnEdit = (s.event=="Change" implies s.screen=="Countdown") and
    ((running or s.event.in(Set("Save","Shortcut"))) implies s.observed==s.edited)
  /// 12. An outdated tab explains the required refresh on the next interaction.
  val RefreshGuidance = s.oldTab implies (not(running) and s.target=="None" and
    (s.event.in(Set("Move","Shortcut")) implies s.screen=="Refresh this tab"))
}

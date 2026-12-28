module recognition {
  // A fresh pointer movement in an enabled, focused tab on post text.
  // Reference expectations come from the fixtures, independent of the detector.
  pure val pages = Set("Home","Trending","Standalone","Browse","Private","Unsupported")
  pure val cards = Set("Plain","FullRow","NoTextId","Compact","Repost","Quote","Protected","Ambiguous","DuplicateQuote","PrivateArea")
  pure def required(p:str,c:str):bool =
    Set("Home","Trending","Standalone","Browse").contains(p) and
    Set("Plain","FullRow","NoTextId","Compact","Repost","Quote").contains(c)
  pure def expected(c:str):str =
    if(c=="Quote") "Inner" else if(c=="Repost") "Original" else "Author"

  // Implementation decisions. FullRow and NoTextId isolate the two
  // markup changes which occur together in Compact.
  pure def supported(p:str):bool =
    p=="Home" or p=="Trending" or p=="Standalone" or p=="Browse"
  pure def outerLink(c:str):bool = c=="FullRow" or c=="Compact"
  pure def hasId(c:str):bool = c!="NoTextId" and c!="Compact"
  pure def recognizes(p:str,c:str):bool =
    supported(p) and c!="PrivateArea" and c!="Protected" and c!="Ambiguous" and c!="DuplicateQuote" and
    (not(outerLink(c)) or rowVerified(c)) and (hasId(c) or uniqueBody(p,c))
  pure def rowVerified(c:str):bool = c.in(Set("Compact","FullRow"))
  pure def uniqueBody(p:str,c:str):bool = c.in(Set("NoTextId","Compact"))
  pure def owner(c:str):str =
    if(c=="Repost") "Original" else if(c=="Quote") "Inner" else "Author"

  type State = { page:str, card:str, screen:str, cue:str, late:bool, event:str, sent:str }
  var s:State
  // Monitor environmental changes independently of the cancellation code.
  var invalidated:bool
  pure def idle(p:str,c:str,late:bool):State =
    {page:p,card:c,screen:"Feed",cue:"None",late:late,event:"None",sent:"None"}
  pure def controls(screen:str):Set[str] =
    if(screen=="Countdown") Set("Esc to cancel") else Set()
  action init = {
    nondet p = pages.oneOf()
    nondet c = cards.oneOf()
    all {s'=idle(p,c,false),invalidated'=false}
  }
  val running = s.screen=="Countdown"
  val accepts = recognizes(s.page,s.card)
  val wanted = required(s.page,s.card)
  val stopped = idle(s.page,s.card,s.late or running)
  action MoveOntoText = all {invalidated'=false,
    not(running),
    s'={...s,event:"Move",sent:"None",screen:if(accepts) "Countdown" else "Feed",
        cue:if(accepts) owner(s.card) else "None"}
  }
  action PreviewTimer = all {invalidated'=false,
    running,s.event!="Preview",
    s'={...s,event:"Preview",sent:s.cue}
  }
  // Outputs are handoffs to the existing hover model. No persistence assumed.
  action SaveTimer = all {invalidated'=false,
    running,s'={...idle(s.page,s.card,s.late),event:"Save",sent:s.cue}
  }
  action OptionX = {
    val result = if(accepts) "Feed" else if(supported(s.page)) "Unverified post" else "Unsupported page"
    all {invalidated'=false, s'={...stopped,event:"Shortcut",screen:result,sent:if(accepts) owner(s.card) else "None"}}
  }
  action Scroll = all {invalidated'=true,running,s'=stopped}
  action Escape = all {invalidated'=true,controls(s.screen).contains("Esc to cancel"),s'=stopped}
  action HintEnds = all {invalidated'=false,s.screen.in(Set("Unverified post","Unsupported page")),s'=stopped}
  action Navigate = {
    nondet p = pages.oneOf()
    // A surviving private node stays restricted even after Back.
    all {invalidated'=true, s'=idle(p,if(s.page=="Private" or s.page=="Unsupported") "PrivateArea" else s.card,stopped.late)}
  }
  action ReplaceCard = {
    nondet c = cards.oneOf()
    // Also covers a new version of the same layout or author.
    all {invalidated'=true, s'=idle(s.page,c,stopped.late)}
  }
  // Any obsolete callback, even while a fresh timer is live for the same post.
  action LateCallback = all {invalidated'=false,
    s.late,s'={...s,late:false,event:"Obsolete",sent:"None"}
  }
  action step = any {MoveOntoText,PreviewTimer,SaveTimer,OptionX,Scroll,Escape,HintEnds,Navigate,ReplaceCard,LateCallback}

  /// Moving onto eligible post text starts a countdown on every supported view.
  val CountdownStarts = (s.event=="Move" and wanted) implies running
  /// A repost targets the original author and a quote targets the quoted author.
  val RightAuthor = (running implies s.cue==expected(s.card)) and
    ((s.event.in(Set("Preview","Save","Shortcut")) and wanted) implies s.sent==expected(s.card))
  /// Scrolling, switching pages or replacing a card cancels stale work.
  val StaleWorkCancelled = (s.event=="Obsolete" implies s.sent=="None") and
    (invalidated implies not(running) and s.sent=="None")
  /// Private, protected and ambiguous content never reaches preview or save.
  val PrivateStaysPrivate = (not(wanted)) implies not(running) and s.sent=="None"
  /// Option + X on an unsupported page or unverified post explains the failure without saving.
  val ExplainRefusal = (s.event=="Shortcut" and not(wanted)) implies
    s.sent=="None" and s.screen==(if(s.page.in(Set("Unsupported","Private"))) "Unsupported page" else "Unverified post")
}

module coverage {
  // A fresh run starts empty. No discovery from the implementation.
  pure val required = Set("Home","Following","Trending","Search","Profile","Standalone","Embedded")
  var passed:Set[str]
  var screen:str
  action init = all {passed'=Set(),screen'="Checking"}
  action CorrectInspection = {
    nondet layout = required.oneOf()
    all {screen=="Checking",not(passed.contains(layout)),passed'=passed.union(Set(layout)),screen'=screen}
  }
  action Failure = all {screen=="Checking",passed'=passed,screen'="Blocked"}
  action Finish = all {screen=="Checking",passed'=passed,screen'=if(passed==required) "Passed" else "Blocked"}
  action NewBuild = all {passed'=Set(),screen'="Checking"}
  action step = any {CorrectInspection,Failure,Finish,NewBuild}
  /// 7. A missing or silently skipped reference layout must block a passing run.
  val AllLayouts = screen=="Passed" implies passed.size()==7 and required.subseteq(passed)
}

// Option B. Two original sources. Wall time is abstracted to four ticks.
// The clock advances independently even if every tool and inference call hangs.
module bounded {
  type Screen = Collection | Question | Waiting | Answer | Stopped
  type Scope = SavedOnly | Everything
  type Reason = NoneYet | NoMatches | TimeLimit | SourcesChanged | ToolFailure
  pure val budget = 4
  var screen: Screen
  var scope: Scope
  var requested: Scope
  var mayaExists: bool
  var saved: bool
  var readMaya: bool
  var readLeo: bool
  var examined: int
  var matches: int
  var citesMaya: bool
  var citesLeo: bool
  var partial: bool
  var reason: Reason
  var elapsed: int
  var remaining: int
  var restarts: int
  var retired: bool
  var outsideRead: bool
  // Independent policy monitor. This value never controls a transition.
  var expectedRetries: int
  var clockAge: int

  pure def controls(s: Screen): Set[str] = match s {
    | Collection => Set("Ask Flint")
    | Question => Set("Entire archive", "Bookmarked", "Ask", "Return")
    | Waiting => Set("Entire archive", "Bookmarked", "Return")
    | Answer => Set("Entire archive", "Bookmarked", "Return", "Ask again")
    | Stopped => Set("Entire archive", "Bookmarked", "Return", "Ask again")
  }
  pure def shows(c: str, s: Screen): bool = c.in(controls(s))
  val active = screen == Waiting
  val visible = active or screen == Answer
  val eligible = mayaExists and (saved or scope == Everything)
  pure def tally(m: bool, l: bool): int = (if (m) 1 else 0) + (if (l) 1 else 0)
  val freshCount = tally(eligible, scope == Everything)

  action init = all {
    clockAge' = (0),
    screen' = (Collection),
    scope' = (SavedOnly),
    requested' = (SavedOnly),
    mayaExists' = (true),
    saved' = (true),
    readMaya' = (false),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    citesMaya' = (false),
    citesLeo' = (false),
    partial' = (false),
    reason' = (NoneYet),
    elapsed' = (0),
    remaining' = (budget),
    restarts' = (0),
    retired' = (false),
    outsideRead' = (false),
    expectedRetries' = (0)
  }

  action YouOpenAsk = all {
    clockAge' = (clockAge),
    shows("Ask Flint", screen),
    screen' = (Question),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (readMaya),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    citesMaya' = (citesMaya),
    citesLeo' = (citesLeo),
    partial' = (partial),
    reason' = (reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  action YouWidenScope = all {
    clockAge' = (clockAge),
    shows("Entire archive", screen) and scope == SavedOnly,
    screen' = (Question),
    scope' = (Everything),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (false),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    citesMaya' = (false),
    citesLeo' = (false),
    partial' = (false),
    reason' = (NoneYet),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (retired or active),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  action YouNarrowScope = all {
    clockAge' = (clockAge),
    shows("Bookmarked", screen) and scope == Everything,
    screen' = (Question),
    scope' = (SavedOnly),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (false),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    citesMaya' = (false),
    citesLeo' = (false),
    partial' = (false),
    reason' = (NoneYet),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (retired or active),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  action YouReturn = all {
    clockAge' = (clockAge),
    shows("Return", screen) and true,
    screen' = (Collection),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (false),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    citesMaya' = (false),
    citesLeo' = (false),
    partial' = (false),
    reason' = (NoneYet),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (retired or active),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  // Only an explicit new question starts a new budget.
  action YouAsk = all {
    clockAge' = (0),
    shows("Ask", screen) or shows("Ask again", screen),
    screen' = (Waiting),
    scope' = (scope),
    requested' = (scope),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (false),
    readLeo' = (false),
    examined' = (0),
    matches' = (freshCount),
    citesMaya' = (false),
    citesLeo' = (false),
    partial' = (false),
    reason' = (NoneYet),
    elapsed' = (0),
    remaining' = (budget),
    restarts' = (0),
    retired' = (retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (0)
  }

  action FlintReadsMaya = all {
    clockAge' = (clockAge),
    active and mayaExists and (saved or requested == Everything) and not(readMaya),
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (true),
    readLeo' = (readLeo),
    examined' = (examined + 1),
    matches' = (matches),
    citesMaya' = (citesMaya),
    citesLeo' = (citesLeo),
    partial' = (partial),
    reason' = (reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (retired),
    outsideRead' = (outsideRead or not(eligible)),
    expectedRetries' = (expectedRetries)
  }

  action FlintReadsLeo = all {
    clockAge' = (clockAge),
    active and requested == Everything and not(readLeo),
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (readMaya),
    readLeo' = (true),
    examined' = (examined + 1),
    matches' = (matches),
    citesMaya' = (citesMaya),
    citesLeo' = (citesLeo),
    partial' = (partial),
    reason' = (reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (retired),
    outsideRead' = (outsideRead or scope != Everything),
    expectedRetries' = (expectedRetries)
  }

  action TheReplyArrives = all {
    clockAge' = (clockAge),
    active and (examined > 0 or matches == 0),
    screen' = (if (examined > 0) Answer else Stopped),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (readMaya),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    citesMaya' = (readMaya),
    citesLeo' = (readLeo),
    partial' = (examined > 0 and examined < matches),
    reason' = (if (matches == 0) NoMatches else NoneYet),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  action TheToolFails = all {
    clockAge' = (clockAge),
    active,
    screen' = (if (examined > 0) Answer else Stopped),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (readMaya),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    citesMaya' = (readMaya),
    citesLeo' = (readLeo),
    partial' = (examined > 0),
    reason' = (if (matches == 0) NoMatches else ToolFailure),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (true),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  // The watchdog returns reviewed source excerpts as partial even if synthesis never completed.
  action TheClockTicks = all {
    clockAge' = (clockAge + 1),
    visible and remaining > 0,
    screen' = (if (active and remaining == 1) (if (examined > 0) Answer else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (readMaya),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    citesMaya' = (if (active and remaining == 1) (readMaya) else citesMaya),
    citesLeo' = (if (active and remaining == 1) (readLeo) else citesLeo),
    partial' = (if (active and remaining == 1) (examined > 0) else partial),
    reason' = (if (active and remaining == 1) (if (matches == 0) NoMatches else TimeLimit) else reason),
    elapsed' = (elapsed + 1),
    remaining' = (remaining - 1),
    restarts' = (restarts),
    retired' = (if (active and remaining == 1) (true) else retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  // Invalidate only if this change alters the relevant evidence. Never reset elapsed time.
  action AnotherTabDeletesMaya = all {
    clockAge' = (clockAge),
    mayaExists,
    screen' = (if (visible and (eligible)) (if (restarts == 0 and remaining > 0) Waiting else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (false),
    saved' = (false),
    readMaya' = (if (visible and (eligible)) (false) else readMaya),
    readLeo' = (if (visible and (eligible)) (false) else readLeo),
    examined' = (if (visible and (eligible)) (0) else examined),
    matches' = (if (visible and (eligible)) (tally(false, scope == Everything)) else matches),
    citesMaya' = (if (visible and (eligible)) (false) else citesMaya),
    citesLeo' = (if (visible and (eligible)) (false) else citesLeo),
    partial' = (if (visible and (eligible)) (false) else partial),
    reason' = (if (visible and (eligible)) (if (restarts == 0 and remaining > 0) NoneYet else SourcesChanged) else reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (if (visible and (eligible)) (if (restarts == 0 and remaining > 0) restarts + 1 else restarts) else restarts),
    retired' = (if (visible and (eligible)) (active or retired) else retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (if ((screen == Waiting or screen == Answer) and elapsed < budget and (saved or scope == Everything)) 1 else expectedRetries)
  }

  // Invalidate only if this change alters the relevant evidence. Never reset elapsed time.
  action AnotherTabUnbookmarksMaya = all {
    clockAge' = (clockAge),
    saved,
    screen' = (if (visible and (scope == SavedOnly)) (if (restarts == 0 and remaining > 0) Waiting else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (false),
    readMaya' = (if (visible and (scope == SavedOnly)) (false) else readMaya),
    readLeo' = (if (visible and (scope == SavedOnly)) (false) else readLeo),
    examined' = (if (visible and (scope == SavedOnly)) (0) else examined),
    matches' = (if (visible and (scope == SavedOnly)) (tally(false, scope == Everything)) else matches),
    citesMaya' = (if (visible and (scope == SavedOnly)) (false) else citesMaya),
    citesLeo' = (if (visible and (scope == SavedOnly)) (false) else citesLeo),
    partial' = (if (visible and (scope == SavedOnly)) (false) else partial),
    reason' = (if (visible and (scope == SavedOnly)) (if (restarts == 0 and remaining > 0) NoneYet else SourcesChanged) else reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (if (visible and (scope == SavedOnly)) (if (restarts == 0 and remaining > 0) restarts + 1 else restarts) else restarts),
    retired' = (if (visible and (scope == SavedOnly)) (active or retired) else retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (if ((screen == Waiting or screen == Answer) and elapsed < budget and (scope == SavedOnly)) 1 else expectedRetries)
  }

  // Invalidate only if this change alters the relevant evidence. Never reset elapsed time.
  action AnotherTabBookmarksMaya = all {
    clockAge' = (clockAge),
    mayaExists and not(saved),
    screen' = (if (visible and (scope == SavedOnly)) (if (restarts == 0 and remaining > 0) Waiting else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (true),
    readMaya' = (if (visible and (scope == SavedOnly)) (false) else readMaya),
    readLeo' = (if (visible and (scope == SavedOnly)) (false) else readLeo),
    examined' = (if (visible and (scope == SavedOnly)) (0) else examined),
    matches' = (if (visible and (scope == SavedOnly)) (tally(true, scope == Everything)) else matches),
    citesMaya' = (if (visible and (scope == SavedOnly)) (false) else citesMaya),
    citesLeo' = (if (visible and (scope == SavedOnly)) (false) else citesLeo),
    partial' = (if (visible and (scope == SavedOnly)) (false) else partial),
    reason' = (if (visible and (scope == SavedOnly)) (if (restarts == 0 and remaining > 0) NoneYet else SourcesChanged) else reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (if (visible and (scope == SavedOnly)) (if (restarts == 0 and remaining > 0) restarts + 1 else restarts) else restarts),
    retired' = (if (visible and (scope == SavedOnly)) (active or retired) else retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (if ((screen == Waiting or screen == Answer) and elapsed < budget and (scope == SavedOnly)) 1 else expectedRetries)
  }

  // Invalidate only if this change alters the relevant evidence. Never reset elapsed time.
  action MayaCorrectsHerTest = all {
    clockAge' = (clockAge),
    mayaExists,
    screen' = (if (visible and (eligible)) (if (restarts == 0 and remaining > 0) Waiting else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (if (visible and (eligible)) (false) else readMaya),
    readLeo' = (if (visible and (eligible)) (false) else readLeo),
    examined' = (if (visible and (eligible)) (0) else examined),
    matches' = (if (visible and (eligible)) (freshCount) else matches),
    citesMaya' = (if (visible and (eligible)) (false) else citesMaya),
    citesLeo' = (if (visible and (eligible)) (false) else citesLeo),
    partial' = (if (visible and (eligible)) (false) else partial),
    reason' = (if (visible and (eligible)) (if (restarts == 0 and remaining > 0) NoneYet else SourcesChanged) else reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (if (visible and (eligible)) (if (restarts == 0 and remaining > 0) restarts + 1 else restarts) else restarts),
    retired' = (if (visible and (eligible)) (active or retired) else retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (if ((screen == Waiting or screen == Answer) and elapsed < budget and (saved or scope == Everything)) 1 else expectedRetries)
  }

  // Invalidate only if this change alters the relevant evidence. Never reset elapsed time.
  action LeoCorrectsHisTest = all {
    clockAge' = (clockAge),
    true,
    screen' = (if (visible and (scope == Everything)) (if (restarts == 0 and remaining > 0) Waiting else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (if (visible and (scope == Everything)) (false) else readMaya),
    readLeo' = (if (visible and (scope == Everything)) (false) else readLeo),
    examined' = (if (visible and (scope == Everything)) (0) else examined),
    matches' = (if (visible and (scope == Everything)) (freshCount) else matches),
    citesMaya' = (if (visible and (scope == Everything)) (false) else citesMaya),
    citesLeo' = (if (visible and (scope == Everything)) (false) else citesLeo),
    partial' = (if (visible and (scope == Everything)) (false) else partial),
    reason' = (if (visible and (scope == Everything)) (if (restarts == 0 and remaining > 0) NoneYet else SourcesChanged) else reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (if (visible and (scope == Everything)) (if (restarts == 0 and remaining > 0) restarts + 1 else restarts) else restarts),
    retired' = (if (visible and (scope == Everything)) (active or retired) else retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (if ((screen == Waiting or screen == Answer) and elapsed < budget and (scope == Everything)) 1 else expectedRetries)
  }

  // Invalidate only if this change alters the relevant evidence. Never reset elapsed time.
  action AnUnrelatedPostArrives = all {
    clockAge' = (clockAge),
    true,
    screen' = (if (visible and (false)) (if (restarts == 0 and remaining > 0) Waiting else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (if (visible and (false)) (false) else readMaya),
    readLeo' = (if (visible and (false)) (false) else readLeo),
    examined' = (if (visible and (false)) (0) else examined),
    matches' = (if (visible and (false)) (freshCount) else matches),
    citesMaya' = (if (visible and (false)) (false) else citesMaya),
    citesLeo' = (if (visible and (false)) (false) else citesLeo),
    partial' = (if (visible and (false)) (false) else partial),
    reason' = (if (visible and (false)) (if (restarts == 0 and remaining > 0) NoneYet else SourcesChanged) else reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (if (visible and (false)) (if (restarts == 0 and remaining > 0) restarts + 1 else restarts) else restarts),
    retired' = (if (visible and (false)) (active or retired) else retired),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  // An obsolete token has no publication or retrieval authority.
  action TheOldReplyArrives = all {
    clockAge' = (clockAge),
    retired,
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    mayaExists' = (mayaExists),
    saved' = (saved),
    readMaya' = (readMaya),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    citesMaya' = (citesMaya),
    citesLeo' = (citesLeo),
    partial' = (partial),
    reason' = (reason),
    elapsed' = (elapsed),
    remaining' = (remaining),
    restarts' = (restarts),
    retired' = (false),
    outsideRead' = (outsideRead),
    expectedRetries' = (expectedRetries)
  }

  action step = any {
    YouOpenAsk,
    YouWidenScope,
    YouNarrowScope,
    YouReturn,
    YouAsk,
    FlintReadsMaya,
    FlintReadsLeo,
    TheReplyArrives,
    TheToolFails,
    TheClockTicks,
    AnotherTabDeletesMaya,
    AnotherTabUnbookmarksMaya,
    AnotherTabBookmarksMaya,
    MayaCorrectsHerTest,
    LeoCorrectsHisTest,
    AnUnrelatedPostArrives,
    TheOldReplyArrives
  }
  val vars = (screen, scope, requested, mayaExists, saved, readMaya, readLeo, examined, matches, citesMaya, citesLeo, partial, reason, elapsed, remaining, restarts, retired, outsideRead, expectedRetries, clockAge)

  /// Deleting a post removes its contribution to the archive.
  val NoDeletedCitation = not(mayaExists) implies (not(citesMaya) and not(readMaya))
  /// Ask Flint respects the selected scope throughout the investigation.
  val ScopeAtRead = not(outsideRead)
  /// Ask Flint respects the selected scope throughout the investigation.
  val ScopeAtAnswer = screen == Answer implies (scope == requested and
    (citesMaya implies eligible) and (citesLeo implies scope == Everything))
  /// Ask Flint accurately discloses how much evidence it examined.
  val HonestCoverage = visible implies (matches == freshCount and
    examined == tally(readMaya, readLeo) and examined <= matches and
    (screen == Answer implies ((citesMaya iff readMaya) and (citesLeo iff readLeo) and
      (partial iff (examined < matches or reason != NoneYet)))))
  /// An investigation can never restart indefinitely.
  val OneRetry = restarts >= 0 and restarts <= 1 and restarts == expectedRetries
  /// A fixed overall deadline covers the original investigation and the retry.
  val OriginalDeadline = elapsed == clockAge and elapsed + remaining == budget and elapsed <= budget and
    (active implies (remaining > 0 and elapsed < budget))
  /// Within its overall time budget, the user receives an answer, a clearly identified
  /// partial answer, or an actionable explanation of why the investigation could not finish.
  val ClearOutcome = (screen == Answer implies (examined > 0 and
    (partial or (reason == NoneYet and examined == matches)))) and
    (screen == Stopped implies (reason != NoneYet and shows("Ask again", screen)))
  /// A live clock suffices. No fairness is assumed of a model, tool, or source.
  /// Leaving or explicitly changing scope cancels the submitted question.
  temporal InvestigationEnds = weakFair(TheClockTicks, vars) implies
    always(active implies eventually(screen == Answer or screen == Stopped or
      screen == Collection or screen == Question))
}

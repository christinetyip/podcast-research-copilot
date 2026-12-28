// Two potential matches. A version of zero means absent. Leo is never saved.
// atSubmit, leoAtSubmit and age are independent observers of submission and time.
module snapshot {
  type Screen = Collection | Question | Waiting | Answer | Stopped
  type Scope = Bookmarked | Everything
  type Reason = NoneYet | NoMatches | TimeLimit | Deleted | ToolFailure
  pure val budget = 4
  var screen: Screen
  var scope: Scope
  var requested: Scope
  var maya: bool
  var bookmarked: bool
  var version: int
  var leo: bool
  var selected: int
  var includeLeo: bool
  var atSubmit: int
  var leoAtSubmit: bool
  var readVersion: int
  var readLeo: bool
  var examined: int
  var matches: int
  var partial: bool
  var reason: Reason
  var remaining: int
  var age: int
  var retired: bool
  var restarts: int
  pure def controls(s: Screen): Set[str] = match s {
    | Collection => Set("Ask Flint")
    | Question => Set("Entire archive", "Bookmarked", "Proceed", "Close")
    | Waiting => Set("Entire archive", "Bookmarked", "Stop", "Close")
    | Answer => Set("Entire archive", "Bookmarked", "Proceed", "Close")
    | Stopped => Set("Entire archive", "Bookmarked", "Proceed", "Close")
  }
  val active = screen == Waiting
  val visible = active or screen == Answer
  val eligible = maya and (scope == Everything or bookmarked)
  val hasLeo = leo and scope == Everything
  pure def count(a: bool, b: bool): int = (if (a) 1 else 0) + (if (b) 1 else 0)

  action init = all {
    true,
    screen' = (Collection),
    scope' = (Bookmarked),
    requested' = (Bookmarked),
    maya' = (true),
    bookmarked' = (true),
    version' = (1),
    leo' = (false),
    selected' = (0),
    includeLeo' = (false),
    atSubmit' = (0),
    leoAtSubmit' = (false),
    readVersion' = (0),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    partial' = (false),
    reason' = (NoneYet),
    remaining' = (4),
    age' = (0),
    retired' = (false),
    restarts' = (0)
  }

  action YouOpenAsk = all {
    screen == Collection,
    screen' = (Question),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (partial),
    reason' = (reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired),
    restarts' = (restarts)
  }

  action YouClose = all {
    screen != Collection,
    screen' = (Collection),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (0),
    includeLeo' = (false),
    atSubmit' = (0),
    leoAtSubmit' = (false),
    readVersion' = (0),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    partial' = (false),
    reason' = (NoneYet),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired or active),
    restarts' = (restarts)
  }

  action YouStop = all {
    active,
    screen' = (Question),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (0),
    includeLeo' = (false),
    atSubmit' = (0),
    leoAtSubmit' = (false),
    readVersion' = (0),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    partial' = (false),
    reason' = (NoneYet),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired or active),
    restarts' = (restarts)
  }

  action YouWidenScope = all {
    screen != Collection and scope == Bookmarked,
    screen' = (Question),
    scope' = (Everything),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (0),
    includeLeo' = (false),
    atSubmit' = (0),
    leoAtSubmit' = (false),
    readVersion' = (0),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    partial' = (false),
    reason' = (NoneYet),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired or active),
    restarts' = (restarts)
  }

  action YouNarrowScope = all {
    screen != Collection and scope == Everything,
    screen' = (Question),
    scope' = (Bookmarked),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (0),
    includeLeo' = (false),
    atSubmit' = (0),
    leoAtSubmit' = (false),
    readVersion' = (0),
    readLeo' = (false),
    examined' = (0),
    matches' = (0),
    partial' = (false),
    reason' = (NoneYet),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired or active),
    restarts' = (restarts)
  }

  action YouProceed = all {
    "Proceed".in(controls(screen)),
    screen' = (Waiting),
    scope' = (scope),
    requested' = (scope),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (if (eligible) version else 0),
    includeLeo' = (hasLeo),
    atSubmit' = (if (maya and (bookmarked or scope == Everything)) version else 0),
    leoAtSubmit' = (scope == Everything and leo),
    readVersion' = (0),
    readLeo' = (false),
    examined' = (0),
    matches' = (count(eligible,hasLeo)),
    partial' = (false),
    reason' = (NoneYet),
    remaining' = (budget),
    age' = (0),
    retired' = (retired or active),
    restarts' = (0)
  }

  action ReadMaya = all {
    active and selected != 0 and readVersion == 0,
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (selected),
    readLeo' = (readLeo),
    examined' = (examined + 1),
    matches' = (matches),
    partial' = (partial),
    reason' = (reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired),
    restarts' = (restarts)
  }

  action ReadLeo = all {
    active and includeLeo and not(readLeo),
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (true),
    examined' = (examined + 1),
    matches' = (matches),
    partial' = (partial),
    reason' = (reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired),
    restarts' = (restarts)
  }

  action ReplyArrives = all {
    active and (examined > 0 or matches == 0),
    screen' = (if (examined > 0) Answer else Stopped),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (examined < matches),
    reason' = (if (matches == 0) NoMatches else NoneYet),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired),
    restarts' = (restarts)
  }

  action ToolFails = all {
    active,
    screen' = (if (examined > 0) Answer else Stopped),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (examined > 0),
    reason' = (if (matches == 0) NoMatches else ToolFailure),
    remaining' = (remaining),
    age' = (age),
    retired' = (true),
    restarts' = (restarts)
  }

  action ClockTicks = all {
    active,
    screen' = (if (remaining == 1) (if (examined > 0) Answer else Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (if (remaining == 1) (examined > 0) else partial),
    reason' = (if (remaining == 1) (if (matches == 0) NoMatches else TimeLimit) else reason),
    remaining' = (remaining - 1),
    age' = (age + 1),
    retired' = (if (remaining == 1) (true) else retired),
    restarts' = (restarts)
  }

  action MayaBookmarkChanges = all {
    maya,
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (not(bookmarked)),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (partial),
    reason' = (reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired),
    restarts' = (restarts)
  }

  action MayaCorrection = all {
    maya,
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (if (version == 1) 2 else 1),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (partial),
    reason' = (reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired),
    restarts' = (restarts)
  }

  action LeoArrives = all {
    not(leo),
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (true),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (partial),
    reason' = (reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (retired),
    restarts' = (restarts)
  }

  action DeleteMaya = all {
    maya,
    screen' = (if (selected != 0) (Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (false),
    bookmarked' = (false),
    version' = (version),
    leo' = (leo),
    selected' = (if (selected != 0) (0) else selected),
    includeLeo' = (if (selected != 0) (false) else includeLeo),
    atSubmit' = (if (selected != 0) (0) else atSubmit),
    leoAtSubmit' = (if (selected != 0) (false) else leoAtSubmit),
    readVersion' = (if (selected != 0) (0) else readVersion),
    readLeo' = (if (selected != 0) (false) else readLeo),
    examined' = (if (selected != 0) (0) else examined),
    matches' = (if (selected != 0) (0) else matches),
    partial' = (if (selected != 0) (false) else partial),
    reason' = (if (selected != 0) (Deleted) else reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (if (selected != 0) (retired or active) else retired),
    restarts' = (restarts)
  }

  action DeleteLeo = all {
    leo,
    screen' = (if (includeLeo) (Stopped) else screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (false),
    selected' = (if (includeLeo) (0) else selected),
    includeLeo' = (if (includeLeo) (false) else includeLeo),
    atSubmit' = (if (includeLeo) (0) else atSubmit),
    leoAtSubmit' = (if (includeLeo) (false) else leoAtSubmit),
    readVersion' = (if (includeLeo) (0) else readVersion),
    readLeo' = (if (includeLeo) (false) else readLeo),
    examined' = (if (includeLeo) (0) else examined),
    matches' = (if (includeLeo) (0) else matches),
    partial' = (if (includeLeo) (false) else partial),
    reason' = (if (includeLeo) (Deleted) else reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (if (includeLeo) (retired or active) else retired),
    restarts' = (restarts)
  }

  action LateReply = all {
    retired,
    screen' = (screen),
    scope' = (scope),
    requested' = (requested),
    maya' = (maya),
    bookmarked' = (bookmarked),
    version' = (version),
    leo' = (leo),
    selected' = (selected),
    includeLeo' = (includeLeo),
    atSubmit' = (atSubmit),
    leoAtSubmit' = (leoAtSubmit),
    readVersion' = (readVersion),
    readLeo' = (readLeo),
    examined' = (examined),
    matches' = (matches),
    partial' = (partial),
    reason' = (reason),
    remaining' = (remaining),
    age' = (age),
    retired' = (false),
    restarts' = (restarts)
  }

  action step = any { YouOpenAsk, YouClose, YouStop, YouWidenScope, YouNarrowScope, YouProceed, ReadMaya, ReadLeo, ReplyArrives, ToolFails, ClockTicks, MayaBookmarkChanges, MayaCorrection, LeoArrives, DeleteMaya, DeleteLeo, LateReply }
  val vars = (screen, scope, requested, maya, bookmarked, version, leo, selected, includeLeo, atSubmit, leoAtSubmit, readVersion, readLeo, examined, matches, partial, reason, remaining, age, retired, restarts)
  /// 5. Deleting a post removes its contribution, including pending and displayed answers.
  val NoDeletedCitation = (not(maya) implies (selected == 0 and readVersion == 0)) and
    (not(leo) implies (not(includeLeo) and not(readLeo)))
  /// 7. Use the scope, sources and versions at Proceed. Only deletion revokes a
  /// source. A scope change cancels the old request and requires a new submission.
  val SnapshotScope = (visible implies (scope == requested and selected == atSubmit and
    includeLeo == leoAtSubmit)) and (readVersion != 0 implies (visible and readVersion == atSubmit)) and
    (readLeo implies (visible and leoAtSubmit))
  /// 8. Disclose exactly how many snapshot originals were examined.
  val HonestCoverage = visible implies (matches == count(atSubmit != 0, leoAtSubmit) and
    examined == count(readVersion != 0, readLeo) and examined <= matches and
    (screen == Answer implies (partial iff (examined < matches or reason != NoneYet))))
  /// 9. An investigation can never restart indefinitely.
  val NoRestart = restarts == 0
  val OriginalDeadline = age + remaining == budget and age <= budget and (active implies remaining > 0)
  /// Within its overall time budget, the user receives an answer, a clearly identified
  /// partial answer, or an actionable explanation of why the investigation could not finish.
  val ClearOutcome = (screen == Answer implies examined > 0) and
    (screen == Stopped implies (reason != NoneYet and "Proceed".in(controls(screen))))
  temporal InvestigationEnds = weakFair(ClockTicks, vars) implies
    always(active implies eventually(screen == Answer or screen == Stopped or
      screen == Collection or screen == Question))
}

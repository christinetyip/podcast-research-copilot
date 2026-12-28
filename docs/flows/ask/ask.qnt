// Two relevant sources. Maya is saved, Leo is unsaved. One delayed reply can be in flight.
module ask {
  type Screen = Collection | Question | Waiting | Answer | Unavailable
  type Scope = SavedOnly | Everything
  // Observer only. No action is guarded by this variable.
  var outsideRead: bool
  var screen: Screen
  var scope: Scope
  var requested: Scope
  var saved: bool
  var mayaExists: bool
  var running: bool
  var cancelled: bool
  var readMaya: bool
  var readLeo: bool
  var matches: int
  var examined: int
  var citesMaya: bool
  var citesLeo: bool
  var partial: bool

  pure def controls(s: Screen): Set[str] = match s {
    | Collection => Set("Ask Flint")
    | Question => Set("Entire archive", "Bookmarked", "Ask", "Return")
    | Waiting => Set("Return", "Entire archive", "Bookmarked")
    | Answer => Set("Return", "Entire archive", "Bookmarked")
    | Unavailable => Set("Return", "Ask")
  }
  pure def shows(c: str, s: Screen): bool = c.in(controls(s))

  action init = all {
      outsideRead' = (false),
      screen' = (Collection),
      scope' = (SavedOnly),
      requested' = (SavedOnly),
      saved' = (true),
      mayaExists' = (true),
      running' = (false),
      cancelled' = (false),
      readMaya' = (false),
      readLeo' = (false),
      matches' = (0),
      examined' = (0),
      citesMaya' = (false),
      citesLeo' = (false),
      partial' = (false)
  }

  action YouOpenAsk = all {
      outsideRead' = (outsideRead),
      shows("Ask Flint", screen),
      screen' = (Question),
      scope' = (scope),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (cancelled),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (citesMaya),
      citesLeo' = (citesLeo),
      partial' = (partial)
  }

  action YouWidenScope = all {
      outsideRead' = (outsideRead),
      shows("Entire archive", screen),
      scope == SavedOnly,
      screen' = (Question),
      scope' = (Everything),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (running),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (false),
      citesLeo' = (false),
      partial' = (false)
  }

  action YouNarrowScope = all {
      outsideRead' = (outsideRead),
      shows("Bookmarked", screen),
      scope == Everything,
      screen' = (Question),
      scope' = (SavedOnly),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (running),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (false),
      citesLeo' = (false),
      partial' = (false)
  }

  action YouAsk = all {
      outsideRead' = (outsideRead),
      shows("Ask", screen),
      not(running),
      screen' = (Waiting),
      scope' = (scope),
      requested' = (scope),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (true),
      cancelled' = (false),
      readMaya' = (false),
      readLeo' = (false),
      matches' = ((if (mayaExists and (saved or scope == Everything)) 1 else 0) + (if (scope == Everything) 1 else 0)),
      examined' = (0),
      citesMaya' = (citesMaya),
      citesLeo' = (citesLeo),
      partial' = (partial)
  }

  action YouReturn = all {
      outsideRead' = (outsideRead),
      shows("Return", screen),
      screen' = (Collection),
      scope' = (scope),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (running),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (false),
      citesLeo' = (false),
      partial' = (false)
  }

  action FlintReadsMaya = all {
      outsideRead' = (outsideRead or (not(saved) and scope == SavedOnly)),
      running and mayaExists and (saved or requested == Everything) and not(readMaya),
      screen' = (screen),
      scope' = (scope),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (cancelled),
      readMaya' = (true),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined + 1),
      citesMaya' = (citesMaya),
      citesLeo' = (citesLeo),
      partial' = (partial)
  }

  action FlintReadsLeo = all {
      outsideRead' = (outsideRead or scope != Everything),
      running and requested == Everything and not(readLeo),
      screen' = (screen),
      scope' = (scope),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (cancelled),
      readMaya' = (readMaya),
      readLeo' = (true),
      matches' = (matches),
      examined' = (examined + 1),
      citesMaya' = (citesMaya),
      citesLeo' = (citesLeo),
      partial' = (partial)
  }

  action AnotherTabUnbookmarksMaya = all {
      outsideRead' = (outsideRead),
      saved,
      screen' = (if (scope == SavedOnly and screen == Answer) Question else screen),
      scope' = (scope),
      requested' = (requested),
      saved' = (false),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (cancelled),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (if (scope == SavedOnly) false else citesMaya),
      citesLeo' = (citesLeo),
      partial' = (partial)
  }

  action AnotherTabDeletesMaya = all {
      outsideRead' = (outsideRead),
      mayaExists,
      screen' = (if (screen == Answer) Question else screen),
      scope' = (scope),
      requested' = (requested),
      saved' = (false),
      mayaExists' = (false),
      running' = (running),
      cancelled' = (cancelled),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (false),
      citesLeo' = (false),
      partial' = (partial)
  }

  action TheReplyArrives = all {
      outsideRead' = (outsideRead),
      running,
      screen' = (if (cancelled) screen else Answer),
      scope' = (scope),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (false),
      cancelled' = (cancelled),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (readMaya and not(cancelled)),
      citesLeo' = (readLeo and not(cancelled)),
      partial' = (examined < matches and not(cancelled))
  }

  action TheRequestFails = all {
      outsideRead' = (outsideRead),
      running,
      screen' = (if (cancelled) screen else Unavailable),
      scope' = (scope),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (false),
      cancelled' = (cancelled),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (citesMaya),
      citesLeo' = (citesLeo),
      partial' = (partial)
  }

  action TheRequestTimesOut = all {
      outsideRead' = (outsideRead),
      running and screen == Waiting,
      screen' = (Unavailable),
      scope' = (scope),
      requested' = (requested),
      saved' = (saved),
      mayaExists' = (mayaExists),
      running' = (running),
      cancelled' = (true),
      readMaya' = (readMaya),
      readLeo' = (readLeo),
      matches' = (matches),
      examined' = (examined),
      citesMaya' = (citesMaya),
      citesLeo' = (citesLeo),
      partial' = (partial)
  }

  action step = any {
    YouOpenAsk,
    YouWidenScope,
    YouNarrowScope,
    YouAsk,
    YouReturn,
    FlintReadsMaya,
    FlintReadsLeo,
    AnotherTabUnbookmarksMaya,
    AnotherTabDeletesMaya,
    TheReplyArrives,
    TheRequestFails,
    TheRequestTimesOut
  }
  val vars = (outsideRead, screen, scope, requested, saved, mayaExists, running, cancelled, readMaya, readLeo, matches, examined, citesMaya, citesLeo, partial)

  /// Deleting a post removes its contribution to the archive.
  val NoDeletedCitation =
    not(mayaExists) implies not(citesMaya)

  /// Ask Flint respects the selected scope throughout the investigation.
  val ScopeAtRead =
    not(outsideRead)

  /// Ask Flint respects the selected scope throughout the investigation.
  val ScopeAtAnswer =
    screen == Answer implies (scope == requested and
      (citesMaya implies (mayaExists and (saved or scope == Everything))) and
      (citesLeo implies scope == Everything))

  /// Ask Flint accurately discloses how much evidence it examined.
  val HonestCoverage =
    screen == Answer implies (
      examined == ((if (readMaya) 1 else 0) + (if (readLeo) 1 else 0)) and
      examined <= matches and (partial iff (examined < matches)) and
      (citesMaya iff readMaya) and (citesLeo iff readLeo))
}

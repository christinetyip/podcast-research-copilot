// Two successive inspections, either reply order, on the same X tab.
module inspect {
  type Screen = Feed | Panel | Archive
  type Post = Neither | Theo | Nina
  var screen: Screen
  var target: Post
  var shown: Post
  var firstBusy: bool
  var secondBusy: bool
  var archiveTarget: Post
  var online: bool
  var failed: bool
  var lastChoice: Screen

  pure def controls(s: Screen): Set[str] = match s {
    | Feed => Set("Inspect Theo", "Inspect Nina")
    | Panel => Set("Close", "Inspect Theo", "Inspect Nina", "Open archive")
    | Archive => Set("Back to X")
  }
  pure def shows(c: str, s: Screen): bool = c.in(controls(s))

  action init = all {
      screen' = (Feed),
      target' = (Neither),
      shown' = (Neither),
      firstBusy' = (false),
      secondBusy' = (false),
      archiveTarget' = (Neither),
      online' = (true),
      failed' = (false),
      lastChoice' = (Feed)
  }

  action YouInspectTheo = all {
      shows("Inspect Theo", screen),
      screen' = (Panel),
      target' = (Theo),
      shown' = (Neither),
      firstBusy' = (true),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (false),
      lastChoice' = (Panel)
  }

  action TheTheoReplyArrives = all {
      firstBusy and online,
      screen' = (screen),
      target' = (target),
      shown' = (if (screen == Panel and target == Theo) Theo else shown),
      firstBusy' = (false),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (if (target == Theo) false else failed),
      lastChoice' = (lastChoice)
  }

  action TheTheoRequestFails = all {
      firstBusy,
      screen' = (screen),
      target' = (target),
      shown' = (shown),
      firstBusy' = (false),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (target == Theo or failed),
      lastChoice' = (lastChoice)
  }

  action YouInspectNina = all {
      shows("Inspect Nina", screen),
      screen' = (Panel),
      target' = (Nina),
      shown' = (Neither),
      firstBusy' = (firstBusy),
      secondBusy' = (true),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (false),
      lastChoice' = (Panel)
  }

  action TheNinaReplyArrives = all {
      secondBusy and online,
      screen' = (screen),
      target' = (target),
      shown' = (if (screen == Panel and target == Nina) Nina else shown),
      firstBusy' = (firstBusy),
      secondBusy' = (false),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (if (target == Nina) false else failed),
      lastChoice' = (lastChoice)
  }

  action TheNinaRequestFails = all {
      secondBusy,
      screen' = (screen),
      target' = (target),
      shown' = (shown),
      firstBusy' = (firstBusy),
      secondBusy' = (false),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (target == Nina or failed),
      lastChoice' = (lastChoice)
  }

  action YouCloseThePanel = all {
      shows("Close", screen),
      screen' = (Feed),
      target' = (Neither),
      shown' = (Neither),
      firstBusy' = (firstBusy),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (false),
      lastChoice' = (Feed)
  }

  action YouOpenTheArchive = all {
      shows("Open archive", screen),
      screen' = (Archive),
      target' = (target),
      shown' = (shown),
      firstBusy' = (firstBusy),
      secondBusy' = (secondBusy),
      archiveTarget' = (target),
      online' = (online),
      failed' = (failed),
      lastChoice' = (Archive)
  }

  action YouReturnToX = all {
      shows("Back to X", screen),
      screen' = (Panel),
      target' = (target),
      shown' = (shown),
      firstBusy' = (firstBusy),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (failed),
      lastChoice' = (Panel)
  }

  action TheDesktopSleeps = all {
      online,
      screen' = (screen),
      target' = (target),
      shown' = (shown),
      firstBusy' = (firstBusy),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (false),
      failed' = (failed),
      lastChoice' = (lastChoice)
  }

  action TheDesktopWakes = all {
      not(online),
      screen' = (screen),
      target' = (target),
      shown' = (shown),
      firstBusy' = (firstBusy),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (true),
      failed' = (failed),
      lastChoice' = (lastChoice)
  }

  action ThePostLeavesTheFeed = all {
      screen == Panel,
      screen' = (Feed),
      target' = (Neither),
      shown' = (Neither),
      firstBusy' = (firstBusy),
      secondBusy' = (secondBusy),
      archiveTarget' = (archiveTarget),
      online' = (online),
      failed' = (false),
      lastChoice' = (Feed)
  }

  action step = any {
    YouInspectTheo,
    TheTheoReplyArrives,
    TheTheoRequestFails,
    YouInspectNina,
    TheNinaReplyArrives,
    TheNinaRequestFails,
    YouCloseThePanel,
    YouOpenTheArchive,
    YouReturnToX,
    TheDesktopSleeps,
    TheDesktopWakes,
    ThePostLeavesTheFeed
  }
  val vars = (screen, target, shown, firstBusy, secondBusy, archiveTarget, online, failed, lastChoice)

  /// The popover always shows information for the correct post.
  val CorrectTarget =
    (screen == Panel implies (target != Neither and (shown == Neither or shown == target))) and
    (screen == Archive implies archiveTarget == target)

  /// Background processing never overrides your navigation.
  val KeepDestination =
    screen == lastChoice
}

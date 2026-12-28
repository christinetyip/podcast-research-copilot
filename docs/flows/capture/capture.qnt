// One eligible viewport event, repeated delivery and acknowledgement loss across restarts.
module capture {
  type Screen = Paused | Watching | ClosedPaused | ClosedWatching

  // Observer only. No action is guarded by this variable.
  var accepted: bool
  var screen: Screen
  var queued: bool
  var inTransit: bool
  var committed: bool
  var ackPending: bool
  var received: bool
  var bridge: bool
  var copies: int
  var failure: bool

  pure def controls(s: Screen): Set[str] = match s {
    | Paused => Set("Start capture")
    | Watching => Set("Pause capture")
    | ClosedPaused => Set()
    | ClosedWatching => Set()
  }
  pure def shows(c: str, s: Screen): bool = c.in(controls(s))

  action init = all {
      accepted' = (false),
      screen' = (Paused),
      queued' = (false),
      inTransit' = (false),
      committed' = (false),
      ackPending' = (false),
      received' = (false),
      bridge' = (true),
      copies' = (0),
      failure' = (false)
  }

  action YouStartCapture = all {
      accepted' = (accepted),
      shows("Start capture", screen),
      screen' = (Watching),
      queued' = (queued),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (failure)
  }

  action YouPauseCapture = all {
      accepted' = (accepted),
      shows("Pause capture", screen),
      screen' = (Paused),
      queued' = (queued),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (failure)
  }

  action ThePostEntersView = all {
      accepted' = (true),
      screen == Watching and not(queued) and not(received),
      screen' = (screen),
      queued' = (true),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (false)
  }

  action ChromeCannotStoreThePost = all {
      accepted' = (accepted),
      screen == Watching and not(queued) and not(received),
      screen' = (screen),
      queued' = (queued),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (true)
  }

  action TheWorkerSendsTheEvent = all {
      accepted' = (accepted),
      (screen == Paused or screen == Watching) and queued and bridge and not(inTransit) and not(ackPending),
      screen' = (screen),
      queued' = (queued),
      inTransit' = (true),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (failure)
  }

  action TheHostCommitsThePost = all {
      accepted' = (accepted),
      inTransit and bridge,
      screen' = (screen),
      queued' = (queued),
      inTransit' = (false),
      committed' = (true),
      ackPending' = (true),
      received' = (received),
      bridge' = (bridge),
      copies' = (if (committed) copies else copies + 1),
      failure' = (failure)
  }

  action TheWorkerReceivesTheReceipt = all {
      accepted' = (accepted),
      ackPending and bridge,
      screen' = (screen),
      queued' = (false),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (false),
      received' = (true),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (failure)
  }

  action TheBridgeDisconnects = all {
      accepted' = (accepted),
      bridge,
      screen' = (screen),
      queued' = (queued),
      inTransit' = (false),
      committed' = (committed),
      ackPending' = (false),
      received' = (received),
      bridge' = (false),
      copies' = (copies),
      failure' = (failure)
  }

  action TheBridgeRecovers = all {
      accepted' = (accepted),
      not(bridge),
      screen' = (screen),
      queued' = (queued),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (true),
      copies' = (copies),
      failure' = (failure)
  }

  action ChromeCloses = all {
      accepted' = (accepted),
      screen == Paused or screen == Watching,
      screen' = (if (screen == Paused) ClosedPaused else ClosedWatching),
      queued' = (queued),
      inTransit' = (false),
      committed' = (committed),
      ackPending' = (false),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (failure)
  }

  action YouReopenPaused = all {
      accepted' = (accepted),
      screen == ClosedPaused,
      screen' = (Paused),
      queued' = (queued),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (failure)
  }

  action YouReopenWatching = all {
      accepted' = (accepted),
      screen == ClosedWatching,
      screen' = (Watching),
      queued' = (queued),
      inTransit' = (inTransit),
      committed' = (committed),
      ackPending' = (ackPending),
      received' = (received),
      bridge' = (bridge),
      copies' = (copies),
      failure' = (failure)
  }

  action step = any {
    YouStartCapture,
    YouPauseCapture,
    ThePostEntersView,
    ChromeCannotStoreThePost,
    TheWorkerSendsTheEvent,
    TheHostCommitsThePost,
    TheWorkerReceivesTheReceipt,
    TheBridgeDisconnects,
    TheBridgeRecovers,
    ChromeCloses,
    YouReopenPaused,
    YouReopenWatching
  }
  val vars = (accepted, screen, queued, inTransit, committed, ackPending, received, bridge, copies, failure)

  /// A successfully captured post is never silently lost or duplicated.
  val CaptureDurable =
    (accepted implies (queued or committed)) and
    (received implies committed) and (committed iff (copies == 1)) and
    (not(committed) implies copies == 0)
}

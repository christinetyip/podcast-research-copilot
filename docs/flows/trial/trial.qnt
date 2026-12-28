// One synthetic ID reused after a reset, one outstanding extraction.
// Abstract the monotonic revision check as current versus obsolete.
module trial {
  type Result = Recorded | Queued | Busy | Analyzed | Unavailable
  type Job = Idle | Current | Obsolete
  var live: bool
  var shown: Result
  var job: Job
  action init = all { live' = false, shown' = Recorded, job' = Idle }
  action StartLive = all {
    true,
    live' = (true),
    shown' = (Queued),
    job' = (if (job == Current) Obsolete else job)
  }
  action ChooseReplay = all {
    true,
    live' = (false),
    shown' = (Recorded),
    job' = (if (job == Current) Obsolete else job)
  }
  action Claim = all {
    live and shown == Queued and job == Idle,
    live' = (live),
    shown' = (Busy),
    job' = (Current)
  }
  action Reply = all {
    job != Idle,
    live' = (live),
    shown' = (if (job == Current) Analyzed else shown),
    job' = (Idle)
  }
  action Failure = all {
    job != Idle,
    live' = (live),
    shown' = (if (job == Current) Unavailable else shown),
    job' = (Idle)
  }
  action Retry = all {
    shown == Unavailable,
    live' = (live),
    shown' = (Queued),
    job' = (job)
  }
  action step = any { StartLive, ChooseReplay, Claim, Reply, Failure, Retry }
  val vars = (live, shown, job)

  /// Only explicit replay can show recorded content.
  val HonestMode = (live == (shown != Recorded))
  /// Reset invalidates outstanding work, even for an identical ID.
  val CurrentWork = ((shown == Busy) == (job == Current))
  /// A pending old reply cannot resolve the new run.
  val FreshAfterReset = job == Obsolete implies (shown == Queued or shown == Recorded)
}

// One post with a second capture pending, a worker snapshot and a user override.
module evidence {
  type Screen = Detail | Confirm | Empty
  type Finding = Absent | Original | Revised | Automatic | Corrected
  var screen: Screen
  var source: Finding
  var worker: Finding
  var shown: Finding
  var edited: bool
  var tombstone: bool
  var replay: bool
  var saved: bool
  var note: bool
  var indexed: bool
  var referenced: bool

  pure def controls(s: Screen): Set[str] = match s {
    | Detail => Set("Remove bookmark", "Bookmark", "Add personal note", "Correct extracted information", "Remove from archive...")
    | Confirm => Set("Cancel", "Delete locally")
    | Empty => Set()
  }
  pure def shows(c: str, s: Screen): bool = c.in(controls(s))

  action init = all {
      screen' = (Detail),
      source' = (Original),
      worker' = (Absent),
      shown' = (Original),
      edited' = (false),
      tombstone' = (false),
      replay' = (true),
      saved' = (true),
      note' = (false),
      indexed' = (false),
      referenced' = (false)
  }

  action YouUnbookmark = all {
      shows("Remove bookmark", screen),
      saved,
      screen' = (screen),
      source' = (source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (false),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action YouBookmark = all {
      shows("Bookmark", screen),
      not(saved),
      screen' = (screen),
      source' = (source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (true),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action YouAddANote = all {
      shows("Add personal note", screen),
      not(note),
      screen' = (screen),
      source' = (source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (true),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action YouCorrectTheFinding = all {
      shows("Correct extracted information", screen),
      screen' = (screen),
      source' = (source),
      worker' = (worker),
      shown' = (Corrected),
      edited' = (true),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (false)
  }

  action YouChooseRemoval = all {
      shows("Remove from archive...", screen),
      screen' = (Confirm),
      source' = (source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action YouCancelRemoval = all {
      shows("Cancel", screen),
      screen' = (Detail),
      source' = (source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action YouConfirmRemoval = all {
      shows("Delete locally", screen),
      screen' = (Empty),
      source' = (Absent),
      worker' = (worker),
      shown' = (Absent),
      edited' = (false),
      tombstone' = (true),
      replay' = (replay),
      saved' = (false),
      note' = (false),
      indexed' = (false),
      referenced' = (false)
  }

  action FlintStarts = all {
      worker == Absent and source != Absent,
      screen' = (screen),
      source' = (source),
      worker' = (source),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action FlintFinishes = all {
      worker != Absent,
      screen' = (screen),
      source' = (source),
      worker' = (Absent),
      shown' = (if (worker == source and not(edited)) Automatic else shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (if (worker == source and not(edited)) true else referenced)
  }

  action FlintFails = all {
      worker != Absent,
      screen' = (screen),
      source' = (source),
      worker' = (Absent),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action TheFullTextArrives = all {
      source == Original,
      screen' = (screen),
      source' = (Revised),
      worker' = (worker),
      shown' = (if (edited) Corrected else Revised),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (false),
      referenced' = (false)
  }

  action TheIndexerFinishes = all {
      source != Absent,
      screen' = (screen),
      source' = (source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (true),
      referenced' = (referenced)
  }

  action ChromeReplaysThePost = all {
      replay,
      screen' = (screen),
      source' = (if (tombstone) Absent else source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (false),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action Done = all {
      screen == Empty and worker == Absent and not(replay),
      screen' = (screen),
      source' = (source),
      worker' = (worker),
      shown' = (shown),
      edited' = (edited),
      tombstone' = (tombstone),
      replay' = (replay),
      saved' = (saved),
      note' = (note),
      indexed' = (indexed),
      referenced' = (referenced)
  }

  action step = any {
    YouUnbookmark,
    YouBookmark,
    YouAddANote,
    YouCorrectTheFinding,
    YouChooseRemoval,
    YouCancelRemoval,
    YouConfirmRemoval,
    FlintStarts,
    FlintFinishes,
    FlintFails,
    TheFullTextArrives,
    TheIndexerFinishes,
    ChromeReplaysThePost,
    Done
  }
  val vars = (screen, source, worker, shown, edited, tombstone, replay, saved, note, indexed, referenced)

  /// Your manual corrections always take precedence.
  val ManualWins =
    edited implies (shown == Corrected and not(referenced))

  /// Deleting a post removes its contribution to the archive.
  val DeleteClearsEvidence =
    tombstone implies (source == Absent and shown == Absent and
      not(indexed) and not(referenced) and not(note) and not(saved) and not(edited))

  /// Removing a bookmark preserves the original archived post.
  val UnbookmarkKeepsSource =
    (not(saved) and not(tombstone)) implies (source == Original or source == Revised)
}

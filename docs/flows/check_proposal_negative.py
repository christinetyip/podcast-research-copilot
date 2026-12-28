"""Inject the previous failure and mutations of the new recovery contract."""

from check_continuity_negative import detect


if __name__ == "__main__":
    # Pre-fix behavior: an echoed suggestion immediately ends in failed.
    detect("proposal", "RecoverEcho", 'phase:"retry"', 'phase:"failed"')
    detect("proposal", "BoundedRetry", "hints:false", "hints:true")
    detect(
        "proposal",
        "BoundedRetry",
        's.reply=="echo" and s.calls==1',
        's.reply=="echo" and s.calls<=2',
    )
    detect(
        "proposal",
        "VerifiedOnly",
        "else if(usable)",
        'else if(usable or s.reply=="echo")',
    )
    detect("proposal", "UseValid", "else if(usable)", "else if(usable and s.calls==1)")
    detect("proposal", "Preserve", "if(s.rev!=1)", "if(false)")
    detect(
        "proposal",
        "Preserve",
        'else {...s,phase:"failed"}',
        'else {...s,phase:"failed",saved:false}',
    )
    detect("proposal", "Settles", 'phase:"retry"', 'phase:"check"')

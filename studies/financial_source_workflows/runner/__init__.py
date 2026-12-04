"""Deterministic orchestration; no provider calls at import or planning."""
__all__ = ['build_plan', 'run_assignment', 'write_plan']

def __getattr__(name):
    if name in __all__:
        from . import campaign
        return getattr(campaign, name)
    raise AttributeError(name)

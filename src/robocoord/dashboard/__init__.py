"""Browser dashboard (Issue #8 follow-up): a local web front-end for the real simulation.

``model`` turns the engine's own trace records into the dashboard's state (live and replay alike);
``server`` serves the static UI and a small JSON API on 127.0.0.1. Nothing here simulates: live
sessions run :class:`robocoord.viz.frames.LiveSession` (the evaluation's composition) and replays
read :class:`robocoord.viz.frames.ReplaySession`. Standard library only (torch only for learned
controllers, as everywhere else).
"""

"""Pygame viewer (Issue #8, ADR-7): live sessions on the real engine and trace replay.

Keys — SPACE pause/resume · → / . single step · ← step back (replay) · + / − speed ·
R restart (same seed) · N next seed · P planner · A allocator · C controller · 1/2/3 policy seed ·
V supervisor R+S+D · S predictive shield · L paths · G grid · H help · ESC quit.

Changing an algorithm restarts the episode on the same seed (paired comparison).
"""

from __future__ import annotations

import math
import os
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from robocoord.viz.frames import (
    ALLOCATORS,
    CONTROLLERS,
    PLANNERS,
    Frame,
    LiveSession,
    ReplaySession,
    ViewConfig,
)

BG, FLOOR, WALL, GRID = (255, 255, 255), (250, 251, 253), (197, 204, 214), (236, 239, 243)
TEXT, MUTED, BLUE = (23, 32, 43), (110, 120, 135), (37, 99, 235)
RED, ORANGE, GREEN, OBST = (220, 38, 38), (234, 138, 12), (22, 163, 74), (51, 65, 85)
EVENT_WALL, EVENT_OPEN = (224, 173, 92), (251, 236, 205)  # map-event cells: blocked / opened
SHIELD, DEVIATION = (124, 58, 237), (23, 32, 43)
ROBOT = [(37, 99, 235), (22, 163, 74), (147, 51, 234), (8, 145, 178), (219, 39, 119),
         (101, 163, 13), (79, 70, 229), (13, 148, 136), (192, 38, 211), (2, 132, 199)]  # fmt: skip
PRIO_LOW, PRIO_HIGH = (226, 232, 240), (30, 41, 59)  # fill of task markers: lowest → highest level
HUD_W = 300
#: Every symbol of the map, in drawing order (icon kind, text); drawn in the side panel.
LEGEND = (
    ("robot", "robot (colour per robot)"),
    ("carrying", "robot carrying a task"),
    ("pickup", "pickup (border: assigned robot)"),
    ("dropoff", "drop-off"),
    ("priority", "fill: priority, low → high"),
    ("goal", "current goal"),
    ("path", "reference path (live only)"),
    ("wall", "wall"),
    ("event", "map event: blocked / opened"),
    ("obstacle", "moving obstacle"),
    ("conflict", "proposed conflict"),
    ("supervisor", "supervisor changed the action"),
    ("shield", "shield stopped the move"),
    ("deviation", "deviation (T3: off the path)"),
)


def robot_color(i: int) -> tuple[int, int, int]:
    return ROBOT[i % len(ROBOT)]


def priority_color(p: int, levels: int) -> tuple[int, int, int]:
    """Task-marker fill: light for the lowest priority level, dark for the highest."""
    a = 0.0 if levels <= 1 else min(1.0, max(0.0, (p - 1) / (levels - 1)))
    return (int(PRIO_LOW[0] + (PRIO_HIGH[0] - PRIO_LOW[0]) * a),
            int(PRIO_LOW[1] + (PRIO_HIGH[1] - PRIO_LOW[1]) * a),
            int(PRIO_LOW[2] + (PRIO_HIGH[2] - PRIO_LOW[2]) * a))  # fmt: skip


def dashed_ring(pg: Any, surf: Any, color: tuple[int, int, int], centre: tuple[int, int],
                radius: int, width: int, dashes: int = 8) -> None:  # fmt: skip
    """A ring drawn as ``dashes`` arcs (pygame has no dashed circle)."""
    rect = pg.Rect(0, 0, 2 * radius, 2 * radius)
    rect.center = centre
    step = 2 * math.pi / dashes
    for k in range(dashes):
        pg.draw.arc(surf, color, rect, k * step, k * step + step * 0.55, width)


class Renderer:
    """Draws a :class:`Frame` onto a pygame surface (map left, HUD right)."""

    def __init__(self, pg: Any) -> None:
        self.pg = pg
        self.font = pg.font.SysFont("segoeui,arial,dejavusans", 15)
        self.small = pg.font.SysFont("segoeui,arial,dejavusans", 13)
        self.bold = pg.font.SysFont("segoeui,arial,dejavusans", 17, bold=True)
        self.show_paths = True
        self.show_grid = True
        self.show_help = False

    def draw(self, surf: Any, f: Frame, title: str, status: str, extra: list[str]) -> None:
        pg = self.pg
        surf.fill(BG)
        w, h = surf.get_size()
        area_w, area_h = w - HUD_W - 24, h - 24
        cs = max(2, min(area_w // max(f.width, 1), area_h // max(f.height, 1)))
        ox, oy = 12 + (area_w - cs * f.width) // 2, 12 + (area_h - cs * f.height) // 2

        def rect(x: int, y: int) -> Any:  # cell (x, y), y upwards
            return pg.Rect(ox + x * cs, oy + (f.height - 1 - y) * cs, cs, cs)

        def centre(c: tuple[int, int]) -> tuple[int, int]:
            cx, cy = rect(*c).center
            return int(cx), int(cy)

        pg.draw.rect(surf, FLOOR, (ox, oy, cs * f.width, cs * f.height))
        for ri, row in enumerate(f.rows):
            for x, ch in enumerate(row):
                if ch == "@":
                    pg.draw.rect(surf, WALL, (ox + x * cs, oy + ri * cs, cs, cs))
        for cell, blocked in f.event_cells:  # differs from the initial map: a map event
            pg.draw.rect(surf, EVENT_WALL if blocked else EVENT_OPEN, rect(*cell))
        if self.show_grid and cs >= 8:
            for x in range(f.width + 1):
                pg.draw.line(surf, GRID, (ox + x * cs, oy), (ox + x * cs, oy + f.height * cs))
            for y in range(f.height + 1):
                pg.draw.line(surf, GRID, (ox, oy + y * cs), (ox + f.width * cs, oy + y * cs))
        pg.draw.rect(surf, (207, 213, 221), (ox, oy, cs * f.width, cs * f.height), 1)

        lw = max(1, cs // 8)
        for k in f.tasks:
            if k.status in ("unreleased", "delivered"):
                continue
            # border = the assigned robot's colour (grey while unassigned); fill = priority level
            col = robot_color(k.robot) if k.robot is not None else MUTED
            fill = priority_color(k.priority, f.num_priorities)
            if k.status != "picked":
                pr = rect(*k.pickup).inflate(-cs // 3, -cs // 3)
                pg.draw.rect(surf, fill, pr)
                pg.draw.rect(surf, col, pr, lw)
                if cs >= 16:
                    self._digit(surf, str(k.priority), pr.center, fill)
            cx, cy = centre(k.dropoff)
            d = max(2, cs * 3 // 8)
            pts = [(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)]
            pg.draw.polygon(surf, fill, pts)
            pg.draw.polygon(surf, col, pts, lw)

        if self.show_paths and f.paths_available:
            for r in f.robots:
                if r.path and len(r.path) > 1:
                    pg.draw.lines(surf, _blend(robot_color(r.id), 0.45), False,
                                  [centre(c) for c in r.path], max(2, cs // 5))  # fmt: skip
        for r in f.robots:
            if r.goal is not None:
                pg.draw.circle(surf, robot_color(r.id), centre(r.goal), max(3, cs * 9 // 20), lw)
        for o in f.obstacles:
            pg.draw.rect(surf, OBST, rect(*o).inflate(-cs // 5, -cs // 5), border_radius=cs // 6)

        robots = {f"r{r.id}": r.pos for r in f.robots}
        obst = {f"o{i}": p for i, p in enumerate(f.obstacles)}
        for _, ents in f.conflicts:
            for e in ents:
                pos = robots.get(e) or obst.get(e)
                if pos:
                    pg.draw.circle(surf, RED, centre(pos), max(4, cs * 6 // 10), max(2, cs // 8))
        for rid in f.supervisor:
            pg.draw.circle(surf, ORANGE, centre(f.robots[rid].pos), max(4, cs * 7 // 10),
                           max(2, cs // 8))  # fmt: skip
        for rid in f.shielded:  # the shield replaced this robot's move by "stay"
            pg.draw.rect(surf, SHIELD, rect(*f.robots[rid].pos).inflate(cs // 3, cs // 3),
                         max(2, cs // 8))  # fmt: skip
        for rid in f.deviated:  # T3: off the reference path after its own action
            dashed_ring(pg, surf, DEVIATION, centre(f.robots[rid].pos), max(5, cs * 9 // 10),
                        max(1, cs // 10))  # fmt: skip
        for r in f.robots:
            pg.draw.circle(surf, robot_color(r.id), centre(r.pos), max(2, cs * 2 // 5))
            if r.mode == "to_dropoff":
                pg.draw.circle(surf, BG, centre(r.pos), max(1, cs // 7))
            if cs >= 14:
                t = self.small.render(str(r.id), True, BG)
                surf.blit(t, t.get_rect(center=centre(r.pos)))

        self._hud(surf, f, title, status, extra, w - HUD_W, h)

    def _hud(self, surf: Any, f: Frame, title: str, status: str, extra: list[str], x0: int,
             h: int) -> None:  # fmt: skip
        pg = self.pg
        pg.draw.line(surf, (227, 230, 235), (x0, 0), (x0, h))
        y = 14

        def line(text: str, font: Any = None, color: tuple[int, int, int] = TEXT) -> None:
            nonlocal y
            img = (font or self.font).render(text, True, color)
            surf.blit(img, (x0 + 16, y))
            y += img.get_height() + 4

        line("Multi-Robot Coordination", self.bold)
        for part in title.split(" | "):
            line(part, self.small, MUTED)
        y += 6
        line(status, self.bold, BLUE if "running" in status else TEXT)
        line(f"step {f.t} / {f.max_steps}")
        hud = f.hud

        def fmt(v: Any, pct: bool = False) -> str:
            if v is None:
                return "n/a"
            return f"{100 * v:.1f} %" if pct else str(v)

        y += 6
        line(f"delivered / released   {hud.get('delivered')} / {hud.get('released')}")
        if "completion" in hud:
            line(f"delivered so far       {fmt(hud.get('completion'), True)}")
        line(f"proposed conflicts     {fmt(hud.get('conflicts'))}", color=RED)
        if "collisions" in hud:
            line(f"physical collisions    {fmt(hud.get('collisions'))}", color=GREEN)
        if "planner_calls" in hud:
            line(f"planner calls          {fmt(hud.get('planner_calls'))}")
        if hud.get("supervisor_changes") is not None:
            line(f"supervisor changes     {hud['supervisor_changes']}", color=ORANGE)
        if hud.get("shield_interventions") is not None:
            line(f"shield interventions   {hud['shield_interventions']}", color=ORANGE)
        if not f.paths_available:
            line("replay: reference paths are not", self.small, MUTED)
            line("stored in traces", self.small, MUTED)
        y += 6
        for e in extra:
            line(e, self.small, MUTED)
        y += 6
        if self.show_help:
            for t in __doc__.split("\n\n")[1].replace("\n", " ").split(" · "):
                line(t.strip(), self.small, MUTED)
        else:
            line("Legend  (H: keys)", self.small, TEXT)
            for icon, text in LEGEND:
                self._icon(surf, icon, (x0 + 24, y + 8), f.num_priorities)
                img = self.small.render(text, True, MUTED)
                surf.blit(img, (x0 + 40, y))
                y += max(17, img.get_height() + 2)

    def _digit(self, surf: Any, text: str, center: tuple[int, int],
               fill: tuple[int, int, int]) -> None:  # fmt: skip
        ink = BG if sum(fill) < 384 else TEXT
        img = self.small.render(text, True, ink)
        surf.blit(img, img.get_rect(center=center))

    def _icon(self, surf: Any, kind: str, c: tuple[int, int], levels: int) -> None:
        """A 14-pixel legend icon drawn exactly as on the map."""
        pg, (cx, cy), r = self.pg, c, 6
        box = pg.Rect(cx - r, cy - r, 2 * r, 2 * r)
        if kind == "robot":
            pg.draw.circle(surf, robot_color(0), c, r)
        elif kind == "carrying":
            pg.draw.circle(surf, robot_color(1), c, r)
            pg.draw.circle(surf, BG, c, 2)
        elif kind == "pickup":
            pg.draw.rect(surf, priority_color(1, levels), box.inflate(-2, -2))
            pg.draw.rect(surf, robot_color(0), box.inflate(-2, -2), 2)
        elif kind == "dropoff":
            pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            pg.draw.polygon(surf, priority_color(1, levels), pts)
            pg.draw.polygon(surf, MUTED, pts, 2)
        elif kind == "priority":
            for k in range(3):
                p = 1 + round(k * (levels - 1) / 2) if levels > 1 else 1
                pg.draw.rect(surf, priority_color(p, levels), (cx - r + 5 * k - 2, cy - 4, 5, 8))
        elif kind == "goal":
            pg.draw.circle(surf, robot_color(0), c, r, 2)
        elif kind == "path":
            pg.draw.line(surf, _blend(robot_color(0), 0.45), (cx - r, cy), (cx + r, cy), 3)
        elif kind == "wall":
            pg.draw.rect(surf, WALL, box)
        elif kind == "event":
            pg.draw.rect(surf, EVENT_WALL, box.move(-3, 0).inflate(-6, 0))
            pg.draw.rect(surf, EVENT_OPEN, box.move(3, 0).inflate(-6, 0))
        elif kind == "obstacle":
            pg.draw.rect(surf, OBST, box.inflate(-2, -2), border_radius=3)
        elif kind == "conflict":
            pg.draw.circle(surf, RED, c, r, 2)
        elif kind == "supervisor":
            pg.draw.circle(surf, ORANGE, c, r, 2)
        elif kind == "shield":
            pg.draw.rect(surf, SHIELD, box, 2)
        elif kind == "deviation":
            dashed_ring(pg, surf, DEVIATION, c, r, 1)


def _blend(c: tuple[int, int, int], a: float) -> tuple[int, int, int]:
    return (int(255 - (255 - c[0]) * a), int(255 - (255 - c[1]) * a), int(255 - (255 - c[2]) * a))


def _cycle(values: tuple[str, ...], v: str) -> str:
    return values[(values.index(v) + 1) % len(values)]


class Viewer:
    """Live or replay viewer. ``headless`` renders to an off-screen surface (tests, X-9)."""

    def __init__(self, cfg: ViewConfig | None = None, replay: str | Path | None = None,
                 speed: float = 10.0, size: tuple[int, int] = (1200, 820),
                 headless: bool = False, trace: str | Path | None = None) -> None:  # fmt: skip
        self.cfg, self.trace, self.speed = cfg, trace, speed
        self.index = 0
        self.running = False
        self.message = ""
        self.session: LiveSession | None = None
        self.steps_done, self.t_busy = 0, 0.0
        # Startup errors (unreadable trace, scenario, refused test seed, checkpoint, configuration)
        # propagate to the caller before any window opens; only interactive restarts keep the
        # previous session and show the error in the panel (``_restart``).
        self.replay = ReplaySession(replay) if replay else None
        if self.replay is None:
            self.cfg = cfg or ViewConfig()
            self.session = LiveSession(self.cfg, trace=self.trace)
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        import pygame as pg

        self.pg = pg
        pg.init()
        self.headless = headless
        self.screen = (pg.Surface(size) if headless else
                       pg.display.set_mode(size, pg.RESIZABLE))  # fmt: skip
        if not headless:
            pg.display.set_caption("robocoord viewer")
        self.renderer = Renderer(pg)

    # -------------------------------------------------------------- state
    def _restart(self, cfg: ViewConfig) -> None:
        if self.session is not None:
            self.session.close()
        try:
            self.session = LiveSession(cfg, trace=self.trace)
            self.cfg, self.message = cfg, ""
        except Exception as exc:  # show, keep the previous session
            self.message = f"{type(exc).__name__}: {exc}"[:90]
        self.running = False
        self.steps_done, self.t_busy = 0, 0.0

    def frame(self) -> Frame:
        if self.replay is not None:
            return self.replay.frames[self.index]
        assert self.session is not None
        return self.session.frame

    def step(self, back: bool = False) -> None:
        if self.replay is not None:
            n = len(self.replay.frames)
            self.index = max(0, self.index - 1) if back else min(n - 1, self.index + 1)
            return
        if back or self.session is None:
            return
        t0 = time.perf_counter()
        self.session.step()
        self.t_busy += time.perf_counter() - t0
        self.steps_done += 1

    @property
    def measured_rate(self) -> float | None:
        return self.steps_done / self.t_busy if self.t_busy > 0 else None

    def render(self) -> Any:
        f = self.frame()
        state = "completed" if f.done else "running" if self.running else "paused"
        if self.replay is not None:
            title, extra = f"replay | frame {self.index + 1}/{len(self.replay.frames)}", []
        else:
            assert self.cfg is not None
            title = self.cfg.describe()
            rate = self.measured_rate
            extra = [f"target {self.speed:g} steps/s"
                     + (f" · sim capacity {rate:.0f} steps/s" if rate else "")]  # fmt: skip
        if self.message:
            extra.append(self.message)
        self.renderer.draw(self.screen, f, title, state, extra)
        return self.screen

    # -------------------------------------------------------------- input
    def key(self, k: str) -> bool:
        """Apply one key (pygame key name); returns False to quit."""
        cfg = self.cfg
        if k == "escape":
            return False
        if k == "space":
            self.running = not self.running
        elif k in ("right", "."):
            self.running = False
            self.step()
        elif k == "left":
            self.step(back=True)
        elif k in ("+", "=", "[+]"):
            self.speed = min(120.0, self.speed * 1.5)
        elif k in ("-", "[-]"):
            self.speed = max(0.5, self.speed / 1.5)
        elif k == "l":
            self.renderer.show_paths = not self.renderer.show_paths
        elif k == "g":
            self.renderer.show_grid = not self.renderer.show_grid
        elif k == "h":
            self.renderer.show_help = not self.renderer.show_help
        elif self.replay is None and cfg is not None:
            new = {
                "r": cfg,
                "n": replace(cfg, seed=cfg.seed + 1),
                "p": replace(cfg, planner=_cycle(PLANNERS, cfg.planner)),
                "a": replace(cfg, allocator=_cycle(ALLOCATORS, cfg.allocator)),
                "c": replace(cfg, controller=_cycle(CONTROLLERS, cfg.controller),
                             supervisor=False),
                "v": replace(cfg, supervisor=not cfg.supervisor),
                "s": replace(cfg, shield=not cfg.shield),
                "1": replace(cfg, policy_seed=1),
                "2": replace(cfg, policy_seed=2),
                "3": replace(cfg, policy_seed=3),
            }.get(k)  # fmt: skip
            if new is not None:
                self._restart(new)
        return True

    def loop(self) -> int:
        pg = self.pg
        clock, acc = pg.time.Clock(), 0.0
        while True:
            for ev in pg.event.get():
                if ev.type == pg.QUIT:
                    return 0
                if ev.type == pg.KEYDOWN and not self.key(pg.key.name(ev.key)):
                    return 0
                if ev.type == pg.VIDEORESIZE:
                    self.screen = pg.display.set_mode(ev.size, pg.RESIZABLE)
            dt = clock.tick(60) / 1000
            if self.running and not self.frame().done:
                acc += dt * self.speed
                while acc >= 1 and not self.frame().done:
                    self.step()
                    acc -= 1
            else:
                acc = 0.0
            self.render()
            pg.display.flip()


def run(cfg: ViewConfig | None, replay: str | None, speed: float, trace: str | None,
        headless_steps: int | None, screenshot: str | None) -> int:  # fmt: skip
    v = Viewer(cfg, replay=replay, speed=speed, headless=headless_steps is not None, trace=trace)
    if headless_steps is None:
        return v.loop()
    for _ in range(headless_steps):
        v.step()
    surf = v.render()
    if v.session is not None:
        v.session.close()
    if screenshot:
        v.pg.image.save(surf, screenshot)
    rate = v.measured_rate
    print(f"t={v.frame().t} done={v.frame().done} steps/s={rate:.1f}" if rate else
          f"t={v.frame().t} done={v.frame().done}")  # fmt: skip
    return 0

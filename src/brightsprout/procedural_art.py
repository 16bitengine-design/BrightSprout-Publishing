"""Deterministic, fully local vector-style illustration renderer.

This renderer creates original geometric storybook art without network services or API keys.
It is a code-generated baseline, not a substitute for expert human illustration.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

CANVAS = (1748, 2480)  # A5 at approximately 300 DPI
BASE_W, BASE_H = 874, 1240
ANIMALS = ("lion", "elephant", "giraffe", "rabbit", "fox", "monkey", "bear", "bird", "turtle", "child_a", "child_b")
PALETTE = {
    "sky": "#DCEEFF", "hill": "#B8DFA8", "hill2": "#8CCB8C",
    "sun": "#FFD76A", "tree": "#6EAD68", "leaf": "#A8D58A",
    "animal": "#E8A85B", "accent": "#E98775", "ground": "#D8C18D",
    "skin_medium": "#B97954", "skin_light": "#E8B78F", "hair": "#49352C",
    "shirt_blue": "#6FA8D8", "shirt_green": "#78B978",
    "night_sky": "#31486F", "leaf": "#4F9C62",
    "water": "#91D4E8", "flower": "#E98DB4", "dark": "#263238",
}


def _seed(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def _rgb(hex_colour: str) -> tuple[int, int, int]:
    value = hex_colour.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


class PageIllustrator:
    def __init__(self, colour: bool, seed: int):
        self.colour = colour
        self.rng = random.Random(seed)
        self.image = Image.new("RGB", CANVAS, "white")
        self.draw = ImageDraw.Draw(self.image)
        self.sx = CANVAS[0] / BASE_W
        self.sy = CANVAS[1] / BASE_H
        self.line = 5

    def xy(self, x: float, y: float) -> tuple[int, int]:
        return round(x * self.sx), round(y * self.sy)

    def box(self, x1: float, y1: float, x2: float, y2: float) -> tuple[int, int, int, int]:
        a, b = self.xy(x1, y1), self.xy(x2, y2)
        return a[0], a[1], b[0], b[1]

    def fill(self, name: str) -> str | None:
        return PALETTE.get(name, "#FFFFFF") if self.colour else "white"

    def outline(self) -> str:
        return PALETTE["dark"] if self.colour else "black"

    def ellipse(self, box: tuple[float, float, float, float], fill: str | None = None, width: int = 5):
        self.draw.ellipse(self.box(*box), fill=fill, outline=self.outline(), width=max(2, round(width * self.sx)))

    def line_path(self, points: list[tuple[float, float]], width: int = 5, joint: str = "curve"):
        self.draw.line([self.xy(*p) for p in points], fill=self.outline(), width=max(2, round(width * self.sx)), joint=joint)

    def polygon(self, points: list[tuple[float, float]], fill: str | None):
        self.draw.polygon([self.xy(*p) for p in points], fill=fill, outline=self.outline(), width=max(2, round(4 * self.sx)))

    def scene(self, description: str, page_id: str, character: str | list[str]):
        text = description.lower()
        seed = _seed(page_id + description)
        rng = random.Random(seed)
        night_scene = any(word in text for word in ("night", "evening", "moonlight", "goodnight"))
        sky_fill = self.fill("night_sky") if night_scene else self.fill("sky")
        self.draw.rectangle(self.box(0, 0, BASE_W, BASE_H), fill=sky_fill)
        if not self.colour:
            self.draw.rectangle(self.box(0, 0, BASE_W, BASE_H), fill="white")

        # Page-seeded composition changes keep adjacent pages from reusing one
        # identical stock-like scene while preserving deterministic output.
        if night_scene:
            moon_x, moon_y = rng.randint(675, 770), rng.randint(95, 205)
            self.ellipse((moon_x, moon_y, moon_x + 78, moon_y + 78), self.fill("sun"), 5)
            self.ellipse((moon_x + 24, moon_y - 12, moon_x + 88, moon_y + 54), sky_fill, 0)
            for star_x, star_y in ((125, 190), (260, 125), (560, 250), (730, 360), (420, 170)):
                self.polygon([(star_x,star_y-12),(star_x+4,star_y-4),(star_x+13,star_y),
                              (star_x+4,star_y+4),(star_x,star_y+13),(star_x-4,star_y+4),
                              (star_x-13,star_y),(star_x-4,star_y-4)], self.fill("sun"))
        else:
            sun_x, sun_y = rng.randint(675, 770), rng.randint(95, 205)
            self.ellipse((sun_x, sun_y, sun_x + 92, sun_y + 92), self.fill("sun"), 5)
        for _ in range(3):
            cx, cy = rng.randint(80, 710), rng.randint(120, 340)
            cloud_w = rng.randint(75, 120)
            self.ellipse((cx, cy, cx + cloud_w, cy + 32), sky_fill, 4)
            self.ellipse((cx + 18, cy - 18, cx + 62, cy + 25), sky_fill, 4)
            self.ellipse((cx + 48, cy - 12, cx + 91, cy + 28), sky_fill, 4)

        hill_a, hill_b = rng.randint(560, 700), rng.randint(550, 730)
        self.polygon([
            (0, 770), (rng.randint(100, 210), hill_a),
            (335, rng.randint(700, 790)), (520, hill_b),
            (874, rng.randint(720, 810)), (874, 1240), (0, 1240),
        ], self.fill("hill"))
        self.polygon([
            (0, 900), (rng.randint(150, 280), rng.randint(760, 830)),
            (440, rng.randint(850, 930)), (650, rng.randint(750, 820)),
            (874, rng.randint(850, 940)), (874, 1240), (0, 1240),
        ], self.fill("hill2"))

        if any(word in text for word in ("river", "lake", "pond", "water", "fishing", "stream")):
            water_top = rng.randint(900, 990)
            self.polygon([
                (0, water_top + 20), (250, water_top - 35),
                (480, water_top + 15), (720, water_top - 40),
                (874, water_top + 10), (874, 1240), (0, 1240),
            ], self.fill("water"))
            for y in (water_top + 80, water_top + 145, water_top + 210):
                shift = rng.randint(-20, 20)
                self.line_path([(70 + shift, y), (180, y - 8), (290 - shift, y)], 3)
        if "feather" in text:
            feather_x, feather_y = rng.randint(120, 690), rng.randint(1000, 1080)
            self.polygon([
                (feather_x, feather_y + 70), (feather_x - 24, feather_y + 18),
                (feather_x - 14, feather_y - 32), (feather_x + 8, feather_y - 82),
                (feather_x + 34, feather_y - 24), (feather_x + 25, feather_y + 28),
            ], self.fill("accent"))
            self.line_path([(feather_x, feather_y + 70), (feather_x + 8, feather_y - 82)], 4)
            for offset in (-35, -12, 12, 35):
                self.line_path([(feather_x + 8, feather_y + offset),
                                (feather_x + 25, feather_y + offset - 18)], 2)
        if any(word in text for word in ("leaf", "leaves", "plant", "garden")):
            for leaf_x, leaf_y in ((105, 940), (745, 990), (610, 870)):
                self.ellipse((leaf_x, leaf_y, leaf_x + 78, leaf_y + 32),
                             self.fill("leaf"), 4)
                self.line_path([(leaf_x + 6, leaf_y + 26), (leaf_x + 70, leaf_y + 5)], 2)
        if "path" in text:
            self.polygon([(330, 1240), (540, 1240), (480, 960), (405, 960)],
                         self.fill("paper" if self.colour else "paper"))
        if "splash" in text:
            for drop_x, drop_y in ((155, 940), (240, 1010), (690, 930), (760, 1040)):
                self.ellipse((drop_x, drop_y, drop_x + 18, drop_y + 28), self.fill("water"), 3)
        if any(word in text for word in ("bridge", "footbridge")):
            bridge_y = rng.randint(880, 1010)
            self.polygon([(110, bridge_y + 30), (760, bridge_y + 30),
                          (720, bridge_y + 88), (150, bridge_y + 88)], self.fill("ground"))
            self.line_path([(145, bridge_y + 28), (145, bridge_y - 35),
                            (725, bridge_y - 35), (725, bridge_y + 28)], 7)
            for rail_x in range(210, 700, 90):
                self.line_path([(rail_x, bridge_y - 35), (rail_x, bridge_y + 28)], 5)
        if any(word in text for word in ("rock", "rocks", "stone", "stones", "boulder")):
            for _ in range(4):
                rock_x, rock_y = rng.randint(90, 770), rng.randint(930, 1110)
                rock_w, rock_h = rng.randint(45, 90), rng.randint(28, 55)
                self.ellipse((rock_x, rock_y, rock_x + rock_w, rock_y + rock_h),
                             self.fill("ground"), 4)
        if any(word in text for word in ("nest", "weaver bird", "eggs")):
            branch_y = rng.randint(520, 650)
            self.line_path([(90, branch_y), (410, branch_y + 28), (780, branch_y - 12)], 12)
            nest_x = rng.randint(420, 610)
            self.ellipse((nest_x, branch_y - 18, nest_x + 125, branch_y + 65),
                         self.fill("ground"), 5)
            for egg_x in (nest_x + 35, nest_x + 68):
                self.ellipse((egg_x, branch_y + 2, egg_x + 24, branch_y + 36),
                             self.fill("paper"), 3)
        if any(word in text for word in ("house", "school", "home", "classroom", "village")):
            house_x, house_y = rng.randint(80, 190), rng.randint(720, 840)
            self.draw.rectangle(self.box(house_x, house_y, house_x + 205, house_y + 165),
                                fill=self.fill("ground"), outline=self.outline(), width=5)
            self.polygon([(house_x - 22, house_y), (house_x + 102, house_y - 105),
                          (house_x + 230, house_y)], self.fill("accent"))
            self.draw.rectangle(self.box(house_x + 78, house_y + 75, house_x + 128, house_y + 165),
                                fill=self.fill("tree"), outline=self.outline(), width=4)
        if "market" in text:
            stall_x, stall_y = rng.randint(540, 650), rng.randint(760, 850)
            self.draw.rectangle(self.box(stall_x, stall_y, stall_x + 170, stall_y + 140),
                                fill=self.fill("ground"), outline=self.outline(), width=5)
            self.polygon([(stall_x - 15, stall_y), (stall_x + 85, stall_y - 70),
                          (stall_x + 185, stall_y)], self.fill("accent"))
            for fruit_x in (stall_x + 35, stall_x + 75, stall_x + 115):
                self.ellipse((fruit_x, stall_y + 50, fruit_x + 30, stall_y + 82),
                             self.fill("sun"), 3)
        if any(word in text for word in ("forest", "tree", "jungle", "wood", "grove", "woodland")):
            self.tree(rng.randint(55, 145), rng.randint(590, 700), rng.uniform(0.78, 1.02))
            self.tree(rng.randint(690, 800), rng.randint(610, 710), rng.uniform(0.72, 0.96))
        if any(word in text for word in ("garden", "flower", "meadow", "spring", "plant")):
            for _ in range(4):
                self.flower(rng.randint(70, 810), rng.randint(960, 1120))

        action_words = (
            ("running", ("running", "runs", "run")),
            ("jumping", ("jumping", "jumps", "jump")),
            ("climbing", ("climbing", "climbs", "climb")),
            ("waving", ("waving", "waves", "wave")),
            ("helping", ("helping", "helps", "help")),
            ("pushing", ("pushing", "pushes", "push")),
            ("carrying", ("carrying", "carries", "carry")),
            ("reading", ("reading", "reads", "read")),
            ("playing", ("playing", "plays", "play")),
            ("walking", ("walking", "walks", "walk")),
            ("singing", ("singing", "sings", "sing")),
        )
        action = next((
            action_name for action_name, words in action_words
            if any(re.search(rf"\b{re.escape(word)}\b", text) for word in words)
        ), "standing")
        cast = character if isinstance(character, list) else [character]
        cast = list(dict.fromkeys(cast))[:3]
        if len(cast) == 1:
            placements = [(rng.randint(350, 520), rng.randint(760, 850), rng.uniform(0.82, 1.04))]
        elif len(cast) == 2:
            placements = [
                (rng.randint(205, 285), rng.randint(790, 850), rng.uniform(0.72, 0.84)),
                (rng.randint(585, 665), rng.randint(790, 850), rng.uniform(0.72, 0.84)),
            ]
        else:
            placements = [
                (rng.randint(125, 205), rng.randint(810, 870), rng.uniform(0.64, 0.76)),
                (rng.randint(355, 445), rng.randint(780, 840), rng.uniform(0.68, 0.80)),
                (rng.randint(665, 745), rng.randint(810, 870), rng.uniform(0.64, 0.76)),
            ]
        for cast_index, (species, placement) in enumerate(zip(cast, placements)):
            x, y, scale = placement
            self.animal(species, x, y, scale, seed + cast_index * 97, action)

        if any(word in text for word in ("ball", "play", "game")):
            ball_x, ball_y = rng.randint(610, 720), rng.randint(820, 910)
            self.ellipse((ball_x, ball_y, ball_x + 82, ball_y + 82), self.fill("accent"), 5)
            self.line_path([(ball_x + 42, ball_y), (ball_x + 38, ball_y + 82)], 3)
        if any(word in text for word in ("book", "read", "learn", "school")):
            self.book(rng.randint(75, 150), rng.randint(900, 980))
        if any(word in text for word in ("star", "night", "dream", "moon")):
            self.star(rng.randint(100, 230), rng.randint(300, 430), rng.randint(28, 48))
            self.star(rng.randint(650, 780), rng.randint(360, 470), rng.randint(24, 38))

        for x in range(45, 850, 95):
            y = rng.randint(1080, 1190)
            jitter = rng.randint(-10, 10)
            self.line_path([(x, y), (x - 10 + jitter, y - 24), (x + 2, y - 12), (x + 15 + jitter, y - 30)], 3)

    def tree(self, x: float, y: float, scale: float):
        self.polygon([(x - 22*scale, y + 210*scale), (x + 20*scale, y + 210*scale), (x + 12*scale, y + 20*scale), (x - 12*scale, y + 20*scale)], self.fill("ground"))
        for dx, dy, r in ((0, 0, 75), (-45, 55, 55), (48, 52, 58)):
            self.ellipse((x + dx*scale-r*scale, y + dy*scale-r*scale, x + dx*scale+r*scale, y + dy*scale+r*scale), self.fill("tree"), 5)

    def flower(self, x: float, y: float):
        self.line_path([(x, y), (x, y - 55)], 4)
        for dx, dy in ((0, -65), (18, -48), (0, -32), (-18, -48)):
            self.ellipse((x + dx - 13, y + dy - 13, x + dx + 13, y + dy + 13), self.fill("flower"), 3)
        self.ellipse((x - 8, y - 56, x + 8, y - 40), self.fill("sun"), 3)

    def star(self, x: float, y: float, radius: float):
        pts = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            r = radius if i % 2 == 0 else radius * 0.43
            pts.append((x + math.cos(angle) * r, y + math.sin(angle) * r))
        self.polygon(pts, self.fill("sun"))

    def book(self, x: float, y: float):
        self.polygon([(x, y), (x+70, y-18), (x+70, y+62), (x, y+78)], self.fill("sky"))
        self.polygon([(x+70, y-18), (x+140, y), (x+140, y+78), (x+70, y+62)], self.fill("accent"))
        self.line_path([(x+70, y-18), (x+70, y+62)], 4)

    def animal(self, kind: str, x: float, y: float, scale: float, seed: int, action: str = "standing"):
        kind = kind if kind in ANIMALS else "rabbit"
        body = self.fill("skin_medium" if kind == "child_a" else "skin_light" if kind == "child_b" else "animal")
        dark = self.outline()
        # All characters share a stable silhouette, eye style and limb proportions.
        self.ellipse((x-125*scale, y-90*scale, x+110*scale, y+100*scale), body, 6)
        # Four visible legs with action-dependent poses.
        if action in {"running", "walking"}:
            legs = [
                [(-78, 55), (-112, 105), (-138, 138)],
                [(62, 55), (88, 112), (126, 130)],
            ]
        elif action == "jumping":
            legs = [
                [(-78, 55), (-125, 105), (-160, 78)],
                [(62, 55), (105, 92), (150, 62)],
            ]
        elif action == "climbing":
            legs = [
                [(-78, 55), (-105, 112), (-126, 95)],
                [(62, 55), (84, 105), (118, 148)],
            ]
        else:
            legs = [
                [(-78, 55), (-86, 112), (-86, 145)],
                [(62, 55), (54, 112), (54, 145)],
            ]
        for leg in legs:
            points = [(x + px * scale, y + py * scale) for px, py in leg]
            self.line_path(points, 12)
            foot_x, foot_y = points[-1]
            self.ellipse((foot_x - 22 * scale, foot_y - 10 * scale,
                          foot_x + 22 * scale, foot_y + 18 * scale), body, 4)

        # Front-limb gestures make the page action visible instead of leaving
        # every character in the same passive, front-facing pose.
        if action == "waving":
            self.line_path([(x - 72*scale, y - 35*scale), (x - 105*scale, y - 110*scale),
                            (x - 92*scale, y - 180*scale)], 13)
            self.ellipse((x - 110*scale, y - 195*scale, x - 75*scale, y - 160*scale), body, 4)
        elif action in {"helping", "pushing", "playing"}:
            self.line_path([(x - 75*scale, y - 35*scale), (x - 130*scale, y + 5*scale),
                            (x - 165*scale, y - 8*scale)], 13)
            self.line_path([(x + 70*scale, y - 35*scale), (x + 130*scale, y + 5*scale),
                            (x + 165*scale, y - 8*scale)], 13)
        elif action in {"carrying", "reading"}:
            self.line_path([(x - 75*scale, y - 35*scale), (x - 85*scale, y + 30*scale),
                            (x - 45*scale, y + 45*scale)], 12)
            self.line_path([(x + 70*scale, y - 35*scale), (x + 85*scale, y + 30*scale),
                            (x + 45*scale, y + 45*scale)], 12)
        elif action == "singing":
            self.ellipse((x - 2*scale, y - 132*scale, x + 28*scale, y - 95*scale), dark, 3)
        if action == "running":
            for offset in (0, 22, 44):
                self.line_path([(x - 175*scale - offset, y - 10*scale),
                                (x - 205*scale - offset, y - 10*scale)], 4)
        elif action == "jumping":
            self.line_path([(x - 150*scale, y + 190*scale), (x - 185*scale, y + 215*scale)], 4)
            self.line_path([(x + 145*scale, y + 190*scale), (x + 180*scale, y + 215*scale)], 4)
        face_x, face_y = x + 10*scale, y - 150*scale
        if kind == "elephant":
            self.ellipse((x-78*scale, y-235*scale, x+88*scale, y-55*scale), body, 6)
            self.ellipse((x-155*scale, y-205*scale, x-45*scale, y-65*scale), self.fill("accent"), 5)
            self.ellipse((x+48*scale, y-190*scale, x+125*scale, y-82*scale), body, 5)
            self.line_path([(x+68*scale, y-105*scale), (x+115*scale, y-55*scale),
                            (x+102*scale, y+15*scale), (x+135*scale, y+48*scale)], 19)
            self.polygon([(x+42*scale,y-85*scale),(x+58*scale,y-55*scale),(x+72*scale,y-88*scale)], self.fill("paper"))
            face_x, face_y = x + 22*scale, y - 155*scale
        elif kind == "giraffe":
            self.ellipse((x-32*scale, y-310*scale, x+65*scale, y-72*scale), body, 6)
            self.ellipse((x-52*scale, y-355*scale, x+85*scale, y-250*scale), body, 6)
            self.line_path([(x-15*scale,y-335*scale),(x-22*scale,y-385*scale)], 8)
            self.line_path([(x+45*scale,y-335*scale),(x+52*scale,y-385*scale)], 8)
            for dx, dy in ((-5,-205),(30,-250),(0,-135),(35,-165),(-5,-95)):
                self.polygon([
                    (x+(dx-13)*scale,y+(dy-9)*scale),
                    (x+(dx+7)*scale,y+(dy-15)*scale),
                    (x+(dx+16)*scale,y+(dy+7)*scale),
                    (x+(dx-8)*scale,y+(dy+14)*scale),
                ], self.fill("accent"))
            face_x, face_y = x + 18*scale, y - 305*scale
        elif kind == "lion":
            self.ellipse((x-105*scale, y-250*scale, x+115*scale, y-35*scale), self.fill("accent"), 6)
            for i in range(14):
                angle = i * math.pi / 7
                cx = x + math.cos(angle)*100*scale
                cy = y - 145*scale + math.sin(angle)*100*scale
                self.ellipse((cx-24*scale, cy-25*scale, cx+24*scale, cy+25*scale), self.fill("accent"), 4)
            self.ellipse((x-62*scale, y-220*scale, x+72*scale, y-75*scale), body, 6)
            self.ellipse((x-70*scale, y-220*scale, x-25*scale, y-175*scale), body, 4)
            self.ellipse((x+30*scale, y-220*scale, x+75*scale, y-175*scale), body, 4)
            self.line_path([(x+105*scale,y+25*scale),(x+165*scale,y+70*scale),(x+185*scale,y+20*scale)], 7)
            self.ellipse((x+170*scale,y+4*scale,x+200*scale,y+36*scale), self.fill("accent"), 4)
            face_x, face_y = x + 5*scale, y - 150*scale
        elif kind == "fox":
            self.polygon([(x-90*scale,y+15*scale),(x-205*scale,y-45*scale),
                          (x-185*scale,y+85*scale),(x-95*scale,y+75*scale)], self.fill("accent"))
            self.polygon([(x-190*scale,y-42*scale),(x-145*scale,y-15*scale),
                          (x-182*scale,y+60*scale)], self.fill("paper"))
            self.polygon([(x-58*scale,y-145*scale),(x-72*scale,y-265*scale),
                          (x+5*scale,y-205*scale)], body)
            self.polygon([(x+15*scale,y-205*scale),(x+92*scale,y-270*scale),
                          (x+75*scale,y-135*scale)], body)
            self.ellipse((x-58*scale, y-220*scale, x+78*scale, y-75*scale), body, 6)
            self.ellipse((x+35*scale,y-145*scale,x+115*scale,y-90*scale), self.fill("paper"), 4)
            face_x, face_y = x + 15*scale, y - 165*scale
        elif kind == "monkey":
            self.draw.arc(self.box(x+70*scale,y-10*scale,x+220*scale,y+160*scale),
                          190, 530, fill=dark, width=8)
            self.ellipse((x-70*scale, y-220*scale, x+75*scale, y-72*scale), body, 6)
            self.ellipse((x-90*scale,y-185*scale,x-45*scale,y-130*scale), self.fill("accent"), 4)
            self.ellipse((x+45*scale,y-185*scale,x+90*scale,y-130*scale), self.fill("accent"), 4)
            self.ellipse((x-42*scale,y-175*scale,x+55*scale,y-92*scale), self.fill("paper"), 4)
            face_x, face_y = x + 7*scale, y - 150*scale
        elif kind == "bird":
            self.ellipse((x-105*scale,y-170*scale,x+95*scale,y+35*scale), body, 6)
            self.ellipse((x-12*scale,y-245*scale,x+118*scale,y-125*scale), body, 6)
            self.ellipse((x-82*scale,y-95*scale,x+48*scale,y-8*scale), self.fill("accent"), 4)
            self.polygon([(x+82*scale,y-205*scale),(x+165*scale,y-175*scale),
                          (x+82*scale,y-145*scale)], self.fill("sun"))
            self.polygon([(x-90*scale,y-60*scale),(x-160*scale,y-95*scale),
                          (x-145*scale,y-15*scale)], self.fill("accent"))
            face_x, face_y = x + 40*scale, y - 190*scale
        elif kind == "turtle":
            self.ellipse((x-135*scale,y-155*scale,x+95*scale,y+65*scale), self.fill("tree"), 7)
            self.ellipse((x-105*scale,y-135*scale,x+70*scale,y+40*scale), self.fill("accent"), 5)
            self.line_path([(x-55*scale,y-115*scale),(x-15*scale,y-65*scale),
                            (x+28*scale,y-110*scale)], 4)
            self.line_path([(x-65*scale,y-20*scale),(x-15*scale,y+15*scale),
                            (x+35*scale,y-20*scale)], 4)
            self.ellipse((x+70*scale,y-130*scale,x+205*scale,y-20*scale), body, 6)
            self.ellipse((x+150*scale,y-112*scale,x+178*scale,y-84*scale), self.fill("paper"), 3)
            face_x, face_y = x + 142*scale, y - 80*scale
        elif kind == "rabbit":
            self.ellipse((x-65*scale, y-300*scale, x-5*scale, y-120*scale), body, 6)
            self.ellipse((x+10*scale, y-315*scale, x+75*scale, y-120*scale), body, 6)
            self.ellipse((x-58*scale, y-215*scale, x+70*scale, y-78*scale), body, 6)
            self.ellipse((x-135*scale,y-8*scale,x-82*scale,y+45*scale), self.fill("paper"), 4)
            face_x, face_y = x + 5*scale, y - 155*scale
        elif kind == "bear":
            self.ellipse((x-70*scale,y-225*scale,x+75*scale,y-75*scale), body, 6)
            self.ellipse((x-85*scale,y-235*scale,x-35*scale,y-185*scale), self.fill("accent"), 4)
            self.ellipse((x+35*scale,y-235*scale,x+85*scale,y-185*scale), self.fill("accent"), 4)
            self.ellipse((x-35*scale,y-150*scale,x+45*scale,y-90*scale), self.fill("paper"), 4)
            face_x, face_y = x + 5*scale, y - 155*scale

        elif kind in {"child_a", "child_b"}:
            shirt = self.fill("shirt_blue" if kind == "child_a" else "shirt_green")
            self.draw.rounded_rectangle(
                self.box(x-100*scale, y-78*scale, x+88*scale, y+65*scale),
                radius=round(24*self.sx), fill=shirt, outline=dark, width=5,
            )
            self.ellipse((x-55*scale,y-250*scale,x+62*scale,y-118*scale), body, 6)
            self.draw.rectangle(self.box(x-18*scale,y-125*scale,x+22*scale,y-82*scale),
                                fill=body, outline=dark, width=3)
            hair = self.fill("hair")
            if kind == "child_a":
                self.ellipse((x-62*scale,y-270*scale,x+68*scale,y-188*scale), hair, 5)
                self.polygon([(x-62*scale,y-220*scale),(x-45*scale,y-270*scale),
                              (x-15*scale,y-240*scale),(x+10*scale,y-275*scale),
                              (x+58*scale,y-225*scale)], hair)
            else:
                self.ellipse((x-65*scale,y-270*scale,x+70*scale,y-188*scale), hair, 5)
                self.ellipse((x+42*scale,y-225*scale,x+100*scale,y-150*scale), hair, 5)
                self.polygon([(x-65*scale,y-220*scale),(x-45*scale,y-270*scale),
                              (x+5*scale,y-250*scale),(x+48*scale,y-270*scale),
                              (x+70*scale,y-215*scale)], hair)
            self.ellipse((x-72*scale,y-190*scale,x-48*scale,y-160*scale), body, 3)
            self.ellipse((x+54*scale,y-190*scale,x+78*scale,y-160*scale), body, 3)
            self.polygon([(x-18*scale,y-75*scale),(x+18*scale,y-75*scale),
                          (x,y-48*scale)], self.fill("paper"))
            self.ellipse((x-14*scale,y-2*scale,x+2*scale,y+14*scale), self.fill("sun"), 2)
            self.ellipse((x+18*scale,y-2*scale,x+34*scale,y+14*scale), self.fill("sun"), 2)
            face_x, face_y = x + 5*scale, y - 185*scale

        # Consistent, expressive faces; the eye line follows each species' head.
        self.ellipse((face_x-28*scale, face_y-8*scale, face_x-12*scale, face_y+8*scale), dark, 2)
        self.ellipse((face_x+20*scale, face_y-8*scale, face_x+36*scale, face_y+8*scale), dark, 2)
        self.ellipse((face_x-5*scale, face_y+22*scale, face_x+18*scale, face_y+38*scale), self.fill("accent"), 2)
        self.draw.arc(self.box(face_x-14*scale,face_y+15*scale,
                               face_x+30*scale,face_y+58*scale), 10, 160, fill=dark, width=5)
        if kind in {"fox", "rabbit", "bear"}:
            self.line_path([(face_x-20*scale,face_y+34*scale),(face_x-62*scale,face_y+26*scale)], 2)
            self.line_path([(face_x+25*scale,face_y+34*scale),(face_x+65*scale,face_y+26*scale)], 2)

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(path, format="PNG", optimize=True, dpi=(300, 300))


def render_illustration(description: str, page_id: str, character: str | list[str], output: str | Path, colour: bool) -> Path:
    """Render one page in matching line-art or full-colour style."""
    target = Path(output)
    cast_key = "|".join(character) if isinstance(character, list) else character
    seed = _seed(page_id + "|" + cast_key)
    illustrator = PageIllustrator(colour, seed)
    illustrator.scene(description, page_id, character)
    illustrator.save(target)
    return target


def _canonical_animal(species_text: str) -> str | None:
    text = species_text.lower()
    if re.search(r"\btortoise\b", text):
        return "turtle"
    for animal in ANIMALS:
        if re.search(rf"\b{re.escape(animal)}s?\b", text):
            return animal
    return None


def infer_character(plan: dict[str, Any], description: str) -> str:
    declared = plan.get("characters", [])
    if declared:
        species = _canonical_animal(str(declared[0].get("species", declared[0].get("name", ""))))
        if species:
            return species
    return _canonical_animal(description) or "rabbit"


def infer_page_characters(plan: dict[str, Any], page_text: str) -> list[str]:
    """Select up to three declared animal characters actually present on this page."""
    text = page_text.lower()
    selected: list[str] = []
    for declared in plan.get("characters", []):
        name = str(declared.get("name", "")).strip().lower()
        species_text = str(declared.get("species", declared.get("name", ""))).lower()
        species = _canonical_animal(species_text)
        name_present = bool(name and re.search(rf"\b{re.escape(name)}\b", text))
        species_present = bool(species and re.search(rf"\b{re.escape(species)}s?\b", text))
        if species and (name_present or species_present) and species not in selected:
            selected.append(species)
        if len(selected) == 3:
            break
    if selected:
        return selected
    return [infer_character(plan, page_text)]


def render_book_plan(plan_path: str | Path, output_dir: str | Path) -> Path:
    """Generate paired page art and a manifest from a scene-by-scene book plan."""
    import json

    source = Path(plan_path).resolve()
    plan = json.loads(source.read_text(encoding="utf-8"))
    pages = plan.get("pages")
    if not isinstance(pages, list) or len(pages) < 36:
        raise ValueError("A book plan must contain at least 36 scene-described pages")
    if not plan.get("book_id") or not plan.get("title"):
        raise ValueError("Book plan requires book_id and title")
    requested_root = Path(output_dir)
    root = requested_root.resolve() if requested_root.is_absolute() else (source.parent / requested_root).resolve()
    assets = root / "assets"
    manifest_pages = []
    for index, page in enumerate(pages, 1):
        page_id = page.get("page_id") or f"page-{index:03d}"
        description = str(page.get("scene_description", "")).strip()
        if not description:
            raise ValueError(f"Page {index} needs a scene_description")
        original = assets / f"{page_id}-line.png"
        solution = assets / f"{page_id}-colour.png"
        page_text = description + " " + str(page.get("story_text", page.get("text", "")))
        page_characters = infer_page_characters(plan, page_text)
        render_illustration(description, page_id, page_characters, original, colour=False)
        render_illustration(description, page_id, page_characters, solution, colour=True)
        manifest_pages.append({
            "page_id": page_id, "scene_description": description,
            "story_beat": page.get("story_beat"),
            "characters": page_characters,
            "story_text": page.get("story_text", page.get("text", "")),
            "illustration_notes": page.get("illustration_notes", ""),
            "original_art": str(original.relative_to(source.parent)),
            "solution_art": str(solution.relative_to(source.parent)),
        })
    declared_species: list[str] = []
    for declared in plan.get("characters", []):
        species_text = str(declared.get("species", declared.get("name", ""))).lower()
        animal = _canonical_animal(species_text)
        if animal and animal not in declared_species:
            declared_species.append(animal)
    illustrated_species = sorted({
        species for page in manifest_pages for species in page.get("characters", [])
    })
    character_coverage = {
        "declared_species": declared_species,
        "illustrated_species": illustrated_species,
        "missing_species": sorted(set(declared_species) - set(illustrated_species)),
    }

    manifest = {
        "schema_version": 1, "book_id": plan["book_id"], "title": plan["title"],
        "book_type": plan.get("book_type") or ("fairy_tale_or_folktale" if plan.get("category") == "fairy_tale_folktale" else "standard_coloring_or_activity"),
        "story_beats": plan.get("story_beats", []),
        "character_coverage": character_coverage,
        "pricing_ugx": plan.get("pricing_ugx", {"original": 8000, "solution": 10000}),
        "pages": manifest_pages,
        "artwork_provenance": {
            "method": "BrightSprout deterministic procedural renderer",
            "model_or_provider": None,
            "external_assets": [],
            "status": "code_generated_original_art",
        },
    }
    # Asset paths were already made relative to source.parent above; the
    # manifest lives beside the source plan, so do not prefix the output root again.
    manifest_path = source.parent / f"{plan['book_id']}-generated-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_path



def render_storybook_artwork(
    plan_path: str | Path,
    output_dir: str | Path,
    output_plan_path: str | Path,
) -> Path:
    """Generate full-colour procedural draft illustrations and attach them to a plan."""
    import json

    from brightsprout.artwork_assets import attach_page_artwork
    from brightsprout.book_types import load_and_validate_book_plan

    source = Path(plan_path).resolve()
    plan = load_and_validate_book_plan(source)
    if plan.get("category") not in {"picture_book", "storybook", "fairy_tale_folktale", "beginner_reader"}:
        raise ValueError("Procedural story artwork supports picture books, storybooks, folktales and beginner readers")
    root = Path(output_dir).resolve()
    generated_dir = root / "generated-art"
    generated_dir.mkdir(parents=True, exist_ok=True)

    rendered = 0
    for page in plan["pages"]:
        description = str(page.get("scene_description") or page.get("illustration_brief") or "").strip()
        if not description:
            raise ValueError(f"Page {page['page_id']} needs a scene description or illustration brief")
        page_text = description + " " + " ".join(
            str(page.get(key, "")) for key in ("text", "story_text", "passage", "heading")
        )
        cast = infer_page_characters(plan, page_text)
        render_illustration(description, page["page_id"], cast,
                            generated_dir / f"{page['page_id']}.png", colour=True)
        rendered += 1
    if rendered == 0:
        raise ValueError("No illustrated pages were found in this book plan")

    target = attach_page_artwork(source, generated_dir, output_plan_path)
    shutil.rmtree(generated_dir, ignore_errors=True)
    updated = json.loads(target.read_text(encoding="utf-8"))
    updated["artwork_provenance"] = {
        "method": "BrightSprout deterministic procedural renderer",
        "model_or_provider": None,
        "asset_count": rendered,
        "status": "procedural_draft_requires_artistic_review",
    }
    updated["production_status"] = "illustrated_draft_requires_visual_editorial_and_print_review"
    target.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target

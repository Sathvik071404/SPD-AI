"""Sparse memory of public sightings. No dungeon dimensions or game object IDs."""

from dataclasses import dataclass, field


Point = tuple[int, int]


@dataclass(frozen=True)
class Tile:
    terrain: str
    walkable: bool
    last_seen: float
    trap: str | None
    plant: str | None
    container: str | None


@dataclass(frozen=True)
class Sighting:
    label: str
    kind: str
    last_seen: float


@dataclass
class FloorMemory:
    tiles: dict[Point, Tile] = field(default_factory=dict)
    visible: set[Point] = field(default_factory=set)
    visited: set[Point] = field(default_factory=set)
    items: dict[Point, Sighting] = field(default_factory=dict)
    entities: dict[Point, Sighting] = field(default_factory=dict)

    def status(self, point):
        if point in self.visible:
            return "visible"
        return "remembered" if point in self.tiles else "unknown"

    def observe(self, obs):
        tick = obs["elapsed_ticks"]
        self.visible.clear()
        self.visited.add(tuple(obs["player"]["cell"]))
        for t in obs["cells"]:
            if not t["visible"]:
                continue
            p = tuple(t["cell"])
            self.visible.add(p)
            self.tiles[p] = Tile(t["terrain"], t["walkable"], tick, t.get("trap"),
                                 t.get("plant"), t.get("container"))
            # Only a new sighting at this coordinate can clear an old report.
            self.entities.pop(p, None)
            if "item" in t:
                self.items[p] = Sighting(t["item"], t.get("loot", {}).get("category", t.get("item_kind", "item")), tick)
            else:
                self.items.pop(p, None)
        for e in obs["entities"]:
            p = tuple(e["cell"])
            if p in self.visible:
                self.entities[p] = Sighting(e["label"], e["kind"], tick)

    def remembered_cells(self):
        for p, t in self.tiles.items():
            if p not in self.visible:
                yield {"cell": list(p), "terrain": t.terrain, "walkable": t.walkable,
                       "last_seen": t.last_seen, "visible": False}

    def objectives(self, terrain):
        return {p for p, t in self.tiles.items() if t.terrain == terrain}

    def traversable(self, p):
        t = self.tiles.get(p)
        return (t is not None and t.walkable and t.trap is None and t.plant is None
                and t.container is None and p not in self.items
                and not (p in self.visible and p in self.entities))


class SpatialMemory:
    def __init__(self):
        self.floors = {}
        self.current = None

    def observe(self, episode, obs):
        key = (episode, obs["branch"], obs["player"]["floor"])
        if key not in self.floors:
            self.floors[key] = FloorMemory()
        floor = self.floors[key]
        if self.current is not None and self.current is not floor:
            self.current.visible.clear()
        self.current = floor
        floor.observe(obs)
        return floor

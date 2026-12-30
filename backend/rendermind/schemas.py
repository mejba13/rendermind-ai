"""Typed, versioned artifacts that agents and workers exchange."""

import hashlib
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

SCHEMA_VERSION = 1
EXPLANATION_MAX = 1000  # what storage accepts; standard.py sets the length agents aim for
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24)]


class Artifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def digest(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()


class Network(Artifact):
    """Layered neural network. `highlight` picks the part under discussion."""

    type: Literal["network"] = "network"
    layers: list[Annotated[int, Field(ge=1, le=6)]] = Field(min_length=2, max_length=5)
    highlight: Literal["none", "input", "hidden", "output", "nodes", "edges"] = "none"


class Table(Artifact):
    """Rows and columns. The first row is the header."""

    type: Literal["table"] = "table"
    rows: list[Annotated[list[Label], Field(min_length=2, max_length=3)]] = Field(min_length=2, max_length=5)

    @model_validator(mode="after")
    def rectangular(self) -> "Table":
        if len({len(r) for r in self.rows}) != 1:
            raise ValueError("every row needs the same number of cells")
        return self


class Clusters(Artifact):
    """Points in space. `sorted=false` shows an unorganised cloud; `query` adds a search point."""

    type: Literal["clusters"] = "clusters"
    groups: list[Label] = Field(min_length=1, max_length=4)
    sorted: bool = True
    query: bool = False


class Flow(Artifact):
    """Ordered steps. `loop` connects the last step to the first."""

    type: Literal["flow"] = "flow"
    steps: list[Label] = Field(min_length=2, max_length=5)
    loop: bool = False


class Bar(Artifact):
    label: Label
    value: float = Field(gt=0, le=1)


class Bars(Artifact):
    """Relative sizes. Always drawn with an 'Illustrative' tag because values are not measured data."""

    type: Literal["bars"] = "bars"
    items: list[Bar] = Field(min_length=2, max_length=5)


class Link(Artifact):
    source: int
    target: int


class Tokens(Artifact):
    """A short sentence as word tiles, with an optional hidden word and attention links."""

    type: Literal["tokens"] = "tokens"
    tokens: list[Annotated[str, StringConstraints(min_length=1, max_length=10)]] = Field(
        min_length=3, max_length=6
    )
    hidden_index: int | None = None
    links: list[Link] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def in_range(self) -> "Tokens":
        used = [i for link in self.links for i in (link.source, link.target)]
        if self.hidden_index is not None:
            used.append(self.hidden_index)
        if any(i < 0 or i >= len(self.tokens) for i in used):
            raise ValueError("token index out of range")
        return self


class Denoise(Artifact):
    """Random points settle into a clear shape."""

    type: Literal["denoise"] = "denoise"
    start: Label
    end: Label


class Filter(Artifact):
    """A small window slides over a pixel grid and lights up the pattern it finds."""

    type: Literal["filter"] = "filter"
    input_label: Label
    output_label: Label


class Versus(Artifact):
    """Two sides compared."""

    type: Literal["versus"] = "versus"
    left: Label
    right: Label
    left_points: list[Label] = Field(min_length=1, max_length=3)
    right_points: list[Label] = Field(min_length=1, max_length=3)


class Nested(Artifact):
    """Fields inside fields, outermost first."""

    type: Literal["nested"] = "nested"
    labels: list[Label] = Field(min_length=2, max_length=4)


class Hub(Artifact):
    """One centre connected to several parts."""

    type: Literal["hub"] = "hub"
    centre: Label
    spokes: list[Label] = Field(min_length=2, max_length=6)


class Tagged(Artifact):
    """Items with an answer tag attached, or with an empty tag slot."""

    type: Literal["tagged"] = "tagged"
    items: list[Label] = Field(min_length=2, max_length=4)
    tags: list[Label | None] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def paired(self) -> "Tagged":
        if len(self.items) != len(self.tags):
            raise ValueError("items and tags must have the same length")
        return self


Visual = Annotated[
    Network | Table | Clusters | Flow | Bars | Tokens | Denoise | Filter | Versus | Nested | Hub | Tagged,
    Field(discriminator="type"),
]


class Evidence(Artifact):
    source_sha256: str
    line: int
    quote: str
    origin: Literal["source", "supplementary"]


class Card(Artifact):
    number: int
    term: str
    definition: str
    chapter: int
    chapter_title: str
    evidence: Evidence


class Host(Artifact):
    """The lecturer on screen. Part of every scene, so a change needs a new approval."""

    name: str = Field(min_length=2, max_length=40)
    role: str = Field(min_length=2, max_length=40)


class Scene(Artifact):
    schema_version: int = SCHEMA_VERSION
    id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    kind: Literal["title", "chapter", "card", "outro"]
    objective: str
    kicker: str
    title: str
    body: str
    narration: str
    explanation: str = ""  # written by an agent, so a person must approve it
    visual: Visual
    evidence: list[Evidence]
    host: Host | None = None


Line = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^\n*#]+$")]


class Package(Artifact):
    """What makes someone press play, and what they keep. Part of the storyboard, so approvals cover it."""

    hook: Annotated[Line, Field(min_length=40, max_length=160)]
    promise: Annotated[Line, Field(min_length=30, max_length=110)]
    takeaway: Annotated[Line, Field(min_length=40, max_length=160)]
    thumbnail: Annotated[Line, Field(min_length=6, max_length=32)]
    title: Annotated[Line, Field(min_length=20, max_length=70)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=120, max_length=700)]
    tags: list[Annotated[Line, Field(min_length=2, max_length=30)]] = Field(min_length=5, max_length=12)


class Storyboard(Artifact):
    schema_version: int = SCHEMA_VERSION
    title: str
    source_sha256: str
    scenes: list[Scene] = Field(min_length=1)
    # Left out when empty, so the hash of a storyboard made before this field existed stays the same.
    package: Package | None = Field(default=None, exclude_if=lambda p: p is None)


class Cue(Artifact):
    start: float = Field(ge=0)
    end: float
    text: str


class Finding(Artifact):
    rule: str
    severity: Literal["blocking", "warning", "info"]
    message: str
    scene_id: str | None = None
    timecode: float | None = None

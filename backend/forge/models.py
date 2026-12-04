"""Data model. Field names are a contract shared with the frontend (spec section 5.2)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal, get_args

from pydantic import BaseModel, Field, field_validator

StageName = Literal[
    "intake", "research", "design", "source_parts", "learn", "scene", "models", "cad", "assess", "guide"
]
STAGES: list[StageName] = [
    "intake", "research", "design", "source_parts", "learn", "scene", "models", "cad", "assess", "guide",
]


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0       # includes thinking
    thinking_tokens: int = 0
    web_searches: int = 0
    cache_creation_input_tokens: int = 0   # billed at the cache-write rate (not in input_tokens)
    cache_read_input_tokens: int = 0       # billed at the cache-read rate (not in input_tokens)
    cost_usd: float = 0.0        # estimate at list price

    def add(self, other: "Usage") -> None:
        self.cache_creation_input_tokens += other.cache_creation_input_tokens
        self.cache_read_input_tokens += other.cache_read_input_tokens
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.thinking_tokens += other.thinking_tokens
        self.web_searches += other.web_searches
        self.cost_usd = round(self.cost_usd + other.cost_usd, 6)

    def sub(self, other: "Usage") -> None:
        self.input_tokens -= other.input_tokens
        self.output_tokens -= other.output_tokens
        self.thinking_tokens -= other.thinking_tokens
        self.web_searches -= other.web_searches
        self.cost_usd = round(self.cost_usd - other.cost_usd, 6)


class LogEntry(BaseModel):
    seq: int                     # per project, starts at 1, strictly increasing
    ts: datetime
    stage: str | None = None     # None for pipeline-level lines
    level: Literal["info", "warn", "error", "debug"] = "info"
    msg: str
    data: dict = Field(default_factory=dict)


class StageStatus(BaseModel):
    state: Literal["pending", "running", "done", "error", "skipped"] = "pending"
    message: str = ""
    started_at: datetime | None = None
    finished_at: datetime | None = None
    usage: Usage | None = None
    attempt: int = 1


# ---- Brief -----------------------------------------------------------------
class Brief(BaseModel):
    title: str
    goal: str
    requirements: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    skill_level: Literal["beginner", "intermediate", "advanced"] = "beginner"
    owned_parts_used: list[str] = Field(default_factory=list)


# ---- Prior art -------------------------------------------------------------
class PriorArtItem(BaseModel):
    title: str
    url: str
    kind: Literal["product", "project", "video", "article"]
    summary: str
    takeaways: list[str] = Field(default_factory=list)


class PriorArt(BaseModel):
    items: list[PriorArtItem] = Field(default_factory=list)


# ---- Design ----------------------------------------------------------------
ComponentCategory = Literal[
    "microcontroller", "sensor", "actuator", "power", "passive", "module",
    "mechanical", "display", "connector",
]
SignalType = Literal["power", "ground", "data", "analog", "pwm", "i2c", "spi", "uart", "other"]


class Component(BaseModel):
    id: str
    name: str
    role: str
    category: ComponentCategory
    key_specs: dict[str, str] = Field(default_factory=dict)
    qty: int = 1
    owned: bool = False
    size_mm: list[float] = Field(default_factory=lambda: [20.0, 5.0, 20.0])


class Connection(BaseModel):
    from_component: str
    from_pin: str
    to_component: str
    to_pin: str
    signal: SignalType = "other"
    note: str = ""


class Design(BaseModel):
    summary: str
    components: list[Component] = Field(default_factory=list)
    connections: list[Connection] = Field(default_factory=list)
    power_notes: str = ""
    firmware_outline: list[str] = Field(default_factory=list)
    safety_notes: list[str] = Field(default_factory=list)


# ---- BOM -------------------------------------------------------------------
class Alternative(BaseModel):
    vendor: str
    url: str | None = None
    unit_price: float | None = None


class BomItem(BaseModel):
    component_id: str
    name: str
    qty: int = 1
    unit_price: float | None = None
    currency: str = "EUR"
    vendor: str = ""
    url: str | None = None
    alternatives: list[Alternative] = Field(default_factory=list)
    owned: bool = False
    notes: str = ""


class Bom(BaseModel):
    currency: str = "EUR"
    items: list[BomItem] = Field(default_factory=list)
    total_estimate: float = 0.0
    total_excluding_owned: float = 0.0
    priced_on: str = ""
    disclaimer: str = "Estimated prices - verify before buying"


# ---- Learning --------------------------------------------------------------
class LearningResource(BaseModel):
    title: str
    url: str
    kind: Literal["video", "article", "docs"]
    minutes: int | None = None


class LearningTopic(BaseModel):
    topic: str
    why_it_matters: str
    resources: list[LearningResource] = Field(default_factory=list)


class Learning(BaseModel):
    topics: list[LearningTopic] = Field(default_factory=list)


# ---- Scene -----------------------------------------------------------------
class ScenePin(BaseModel):
    name: str
    offset_mm: list[float]


PartModel = Literal[
    # boards
    "esp32_devkit", "arduino_uno", "arduino_nano", "pi_pico", "generic_mcu_board", "breadboard_half",
    "perfboard", "relay_module", "buck_converter", "sensor_module", "soil_sensor_capacitive",
    # displays
    "display_oled", "display_eink", "display_lcd1602",
    # discrete
    "mosfet_to220", "resistor", "diode", "capacitor_electrolytic", "led_5mm", "push_button",
    "potentiometer", "buzzer",
    # motion
    "pump_submersible", "dc_motor", "servo_sg90",
    # power
    "usb_c_psu", "battery_18650", "battery_holder", "lipo_pouch",
    # connectors
    "terminal_block", "jst_connector", "wire_bundle", "tubing",
    # context
    "plant_pot", "water_tank",
    # fallbacks
    "generic_box", "generic_cylinder", "generic_board",
]
PART_MODEL_KEYS: tuple[str, ...] = get_args(PartModel)


def _legacy_cad(v):
    """Old saved projects stored the hint as {"mpn","catalog_key","kicad"}; collapse it to the string form."""
    if isinstance(v, dict):
        if v.get("catalog_key"):
            return f"catalog:{v['catalog_key']}"
        if v.get("kicad"):
            return f"kicad:{v['kicad']}"
        if v.get("mpn"):
            return f"mpn:{v['mpn']}"
        return None
    return v


class ScenePart(BaseModel):
    id: str
    label: str
    shape: Literal["box", "cylinder", "board"] = "box"
    size_mm: list[float]
    position_mm: list[float]          # bench (exploded) layout
    rotation_deg: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    color_hint: Literal["cyan", "amber", "green", "red", "violet"] = "cyan"
    pins: list[ScenePin] = Field(default_factory=list)
    # v2 (all optional; v1 projects load unchanged)
    model: PartModel = "generic_box"
    assembled_position_mm: list[float] | None = None   # None -> same as position_mm
    assembled_rotation_deg: list[float] | None = None
    mount: Literal["enclosure", "lid", "external"] = "enclosure"
    explode_order: int = 0            # 0 comes out first after the lid; equal numbers move together
    is_context: bool = False          # scenery that is not bought (plant pot, water tank): not in the BOM
    # optional CAD hint for the models stage, one string (kept a plain str so the LLM schema stays small):
    # "catalog:<key>", "kicad:<Lib>/<Name>" or "mpn:<part number>" (case-insensitive prefix)
    cad: str | None = None

    @field_validator("cad", mode="before")
    @classmethod
    def _cad_legacy(cls, v):
        return _legacy_cad(v)


class SceneWire(BaseModel):
    from_part: str
    from_pin: str
    to_part: str
    to_pin: str
    signal: SignalType = "other"


class Standoff(BaseModel):
    position_mm: list[float]      # [x, z] scene frame (absolute, bench plane)
    height_mm: float = 5.0
    hole_d_mm: float = 2.5


class Cutout(BaseModel):
    name: str                     # "USB-C", "tubing", "sensor cable"
    face: Literal["+x", "-x", "+z", "-z", "+y", "-y"]   # scene frame; +y is the lid top
    center_mm: list[float]        # [u, v] on that face, from the face centre, mm
    size_mm: list[float]          # [w, h]; a circle uses w as its diameter
    shape: Literal["rect", "circle"] = "rect"


class EnclosureSpec(BaseModel):
    center_mm: list[float]        # scene position of the BASE's bottom-centre: [x, 0, z]
    outer_mm: list[float]         # [width X, height Y (base + lid), depth Z]
    wall_mm: float = 2.0
    lid_height_mm: float = 8.0    # top slab of the outer height that is the lid
    standoffs: list[Standoff] = Field(default_factory=list)
    cutouts: list[Cutout] = Field(default_factory=list)


class Scene(BaseModel):
    parts: list[ScenePart] = Field(default_factory=list)
    wires: list[SceneWire] = Field(default_factory=list)
    enclosure: EnclosureSpec | None = None


# ---- 3D models ---------------------------------------------------------------
class Asset(BaseModel):
    tier: Literal["user", "vendor", "kicad", "library", "procedural"]
    key: str
    glb_url: str | None = None
    source_url: str | None = None
    license: str | None = None
    attribution: str | None = None
    bbox_mm: list[float] | None = None
    note: str = ""


class SceneAssets(BaseModel):
    parts: dict[str, Asset] = Field(default_factory=dict)


# ---- CAD -------------------------------------------------------------------
class PrintSettings(BaseModel):
    material: str = "PLA"
    layer_height_mm: float = 0.2
    infill_pct: int = 20
    supports: bool = False


class CadDraft(BaseModel):
    """What the LLM returns for the cad stage."""
    part_name: str
    description: str
    script: str
    print_settings: PrintSettings = Field(default_factory=PrintSettings)


class Cad(CadDraft):
    stl_url: str | None = None
    glb_url: str | None = None
    lid_stl_url: str | None = None
    lid_glb_url: str | None = None
    fallback: bool = False        # True when the parametric template was used instead of the AI script
    error: str | None = None


# ---- Assessment ------------------------------------------------------------
class Risk(BaseModel):
    risk: str
    severity: Literal["low", "medium", "high"]
    mitigation: str


class Tool(BaseModel):
    name: str
    why: str
    est_price: float | None = None


class Assessment(BaseModel):
    feasibility_score: int = Field(ge=0, le=100)
    difficulty: Literal["easy", "moderate", "hard", "expert"]
    estimated_hours: float
    estimated_cost: float
    risks: list[Risk] = Field(default_factory=list)
    skill_gaps: list[str] = Field(default_factory=list)
    hazards: list[str] = Field(default_factory=list)
    tools_required: list[Tool] = Field(default_factory=list)
    tools_optional: list[Tool] = Field(default_factory=list)
    verdict: str = ""


# ---- Guide -----------------------------------------------------------------
class GuideStep(BaseModel):
    n: int
    title: str
    summary: str
    details: list[str] = Field(default_factory=list)
    parts_used: list[str] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checkpoint: str = ""
    minutes: int = 10
    assembly_parts: list[str] = Field(default_factory=list)  # scene part ids this step puts in place


class Guide(BaseModel):
    steps: list[GuideStep] = Field(default_factory=list)


# ---- Inventory -------------------------------------------------------------
class InventoryItem(BaseModel):
    name: str
    qty: int = 1
    notes: str = ""


class Inventory(BaseModel):
    items: list[InventoryItem] = Field(default_factory=list)


# ---- Project ---------------------------------------------------------------
class Project(BaseModel):
    id: str
    title: str
    prompt: str
    created_at: datetime
    status: Literal["running", "done", "error"] = "running"
    stages: dict[str, StageStatus] = Field(default_factory=dict)
    mock: bool = False
    brief: Brief | None = None
    prior_art: PriorArt | None = None
    design: Design | None = None
    bom: Bom | None = None
    learning: Learning | None = None
    scene: Scene | None = None
    models: SceneAssets | None = None
    cad: Cad | None = None
    assessment: Assessment | None = None
    guide: Guide | None = None
    usage: Usage = Field(default_factory=Usage)


class ProjectSummary(BaseModel):
    id: str
    title: str
    status: Literal["running", "done", "error"]
    created_at: datetime


def new_project(prompt: str, mock: bool) -> Project:
    return Project(
        id=uuid.uuid4().hex[:8],
        title=prompt.strip()[:60],
        prompt=prompt,
        created_at=datetime.now(timezone.utc),
        status="running",
        stages={s: StageStatus() for s in STAGES},
        mock=mock,
    )

import copy
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from dotenv import dotenv_values

from config import validate_config

STAGE_NAMES = (
    "Descubrimiento de videos",
    "Selección competitiva",
    "Extracción de catálogos",
    "Generación del informe",
)

EXPIRATION_SECONDS = 30 * 86400


def check_api_key_status(base_dir: Path) -> dict:
    """Check whether YOUTUBE_API_KEY is configured without returning its value."""
    env_path = base_dir / ".env"
    file_key = ""
    if env_path.exists():
        values = dotenv_values(env_path)
        file_key = (values.get("YOUTUBE_API_KEY") or "").strip()

    env_key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    if file_key and file_key != "TU_CLAVE_API":
        return {"available": True, "source": ".env"}
    if env_key and env_key != "TU_CLAVE_API":
        return {"available": True, "source": "entorno"}
    return {"available": False, "source": None}


@dataclass
class RunProgressState:
    """Tracks real-time stage states, counters, and progress from engine stdout."""

    stage_states: list[str] = field(
        default_factory=lambda: ["pending", "pending", "pending", "pending"]
    )
    stage_details: list[str] = field(default_factory=lambda: ["", "", "", ""])
    current_stage: int = -1
    progress: int = 0
    progress_label: str = "Listo para iniciar"
    queries_done: int = 0
    queries_total: int = 0
    videos_discovered: int = 0
    channels_selected: int = 0
    catalog_videos: int = 0
    _current_page: int = 0
    _max_pages: int = 1
    _catalog_index: int = 0
    _catalog_total: int = 0


_RE_QUERY = re.compile(r"^\[Query\s+(\d+)/(\d+)\]\s*(.+)$")
_RE_PAGE = re.compile(r"^\[Page\s+(\d+)/(\d+)\]\s*(.+)$")
_RE_UNIQUE_VIDEOS = re.compile(r"^Unique videos:\s*(\d+)$")
_RE_UNIQUE_COLLECTED = re.compile(r"^Unique videos collected:\s*(\d+)\s*\((\d+)\s+queries\)$")
_RE_UNIQUE_CHANNELS = re.compile(r"^Unique channels found:\s*(\d+)$")
_RE_CHANNELS_AFTER = re.compile(r"^Channels after filtering:\s*(\d+)$")
_RE_CATALOG_CHANNEL = re.compile(r"^\[(\d+)/(\d+)\]\s*(.+)$")
_RE_VIDEOS_RETRIEVED = re.compile(r"^Videos retrieved:\s*(\d+)$")
_RE_TOTAL_VIDEOS = re.compile(r"^Total videos:\s*(\d+)$")


def classify_log_line(line: str) -> str:
    """Classify a terminal output line for semantic color highlighting."""
    lower = line.lower()
    if any(
        token in lower
        for token in (
            "http status:",
            "error:",
            "failed",
            "traceback",
            "systemexit",
            "runtimeerror",
            "expired research data",
            "inconsistent research",
            "do not match",
            "pipeline stopped",
        )
    ):
        return "error"

    if any(
        token in line
        for token in (
            "[WARNING]",
            "No new videos",
            "Excluded videos:",
            "Excluded channels:",
        )
    ):
        return "warning"

    if any(
        token in line
        for token in (
            "Saved to",
            "Results saved to",
            "PIPELINE COMPLETE",
            "Configuration loaded",
        )
    ):
        return "success"

    if (
        line.startswith("[1/4]")
        or line.startswith("[2/4]")
        or line.startswith("[3/4]")
        or line.startswith("[4/4]")
        or line.startswith("[Query ")
        or line.startswith("--- ")
        or line.startswith("KITDIRECTOR ")
    ):
        return "accent"

    return "info"


def parse_engine_line(line: str, state: RunProgressState) -> None:
    """Update RunProgressState in-place from a real stdout line produced by the engine."""
    text = line.strip()
    if not text:
        return

    if text.startswith("[1/4]"):
        state.current_stage = 0
        state.stage_states[0] = "running"
        state.stage_details[0] = "Iniciando búsqueda..."
        state.progress = max(state.progress, 2)
        state.progress_label = "Etapa 1/4 · Descubrimiento de videos"
        return

    if text.startswith("[2/4]"):
        if state.stage_states[0] == "running":
            state.stage_states[0] = "completed"
        state.current_stage = 1
        state.stage_states[1] = "running"
        state.stage_details[1] = "Evaluando canales..."
        state.progress = max(state.progress, 40)
        state.progress_label = "Etapa 2/4 · Selección competitiva"
        return

    if text.startswith("[3/4]"):
        for idx in (0, 1):
            if state.stage_states[idx] in ("pending", "running"):
                state.stage_states[idx] = "completed"
        state.current_stage = 2
        state.stage_states[2] = "running"
        state.stage_details[2] = "Extrayendo catálogos..."
        state.progress = max(state.progress, 55)
        state.progress_label = "Etapa 3/4 · Extracción de catálogos"
        return

    if text.startswith("[4/4]"):
        for idx in (0, 1, 2):
            if state.stage_states[idx] in ("pending", "running"):
                state.stage_states[idx] = "completed"
        state.current_stage = 3
        state.stage_states[3] = "running"
        state.stage_details[3] = "Compilando informe..."
        state.progress = max(state.progress, 90)
        state.progress_label = "Etapa 4/4 · Generación del informe"
        return

    # Stage 1 metrics
    if state.current_stage == 0:
        match = _RE_QUERY.match(text)
        if match:
            q_idx, q_tot, q_name = int(match.group(1)), int(match.group(2)), match.group(3)
            state.queries_done = q_idx
            state.queries_total = q_tot
            state._current_page = 0
            state.stage_details[0] = f"Consulta {q_idx}/{q_tot}: {q_name[:28]}"
            base = 2 + int(((q_idx - 1) / max(q_tot, 1)) * 36)
            state.progress = max(state.progress, min(base, 38))
            state.progress_label = f"Etapa 1/4 · Consulta {q_idx}/{q_tot}"
            return

        match = _RE_PAGE.match(text)
        if match:
            p_idx, p_tot = int(match.group(1)), int(match.group(2))
            state._current_page = p_idx
            state._max_pages = max(p_tot, 1)
            q_tot = max(state.queries_total, 1)
            q_base = (max(state.queries_done, 1) - 1) / q_tot
            q_slice = (p_idx / state._max_pages) / q_tot
            pct = 2 + int((q_base + q_slice) * 36)
            state.progress = max(state.progress, min(pct, 39))
            state.stage_details[0] = f"Consulta {state.queries_done}/{q_tot} · Pág {p_idx}/{p_tot}"
            return

        match = _RE_UNIQUE_VIDEOS.match(text)
        if match:
            state.videos_discovered = int(match.group(1))
            return

        match = _RE_UNIQUE_COLLECTED.match(text)
        if match:
            state.videos_discovered = int(match.group(1))
            state.queries_done = int(match.group(2))
            state.queries_total = int(match.group(2))
            state.stage_details[0] = f"{state.videos_discovered} videos únicos"
            return

    # Stage 2 metrics
    if state.current_stage == 1:
        match = _RE_UNIQUE_CHANNELS.match(text)
        if match:
            count = int(match.group(1))
            state.stage_details[1] = f"{count} canales candidatos"
            state.progress = max(state.progress, 46)
            return

        match = _RE_CHANNELS_AFTER.match(text)
        if match:
            count = int(match.group(1))
            state.channels_selected = count
            state.stage_details[1] = f"{count} seleccionados"
            state.progress = max(state.progress, 52)
            return

    # Stage 3 metrics
    if state.current_stage == 2:
        match = _RE_CATALOG_CHANNEL.match(text)
        if match:
            idx, tot, name = int(match.group(1)), int(match.group(2)), match.group(3)
            state._catalog_index = idx
            state._catalog_total = max(tot, 1)
            state.stage_details[2] = f"Canal {idx}/{tot}: {name[:24]}"
            pct = 55 + int(((idx - 1) / state._catalog_total) * 33)
            state.progress = max(state.progress, min(pct, 88))
            state.progress_label = f"Etapa 3/4 · Canal {idx}/{tot}"
            return

        match = _RE_VIDEOS_RETRIEVED.match(text)
        if match:
            state.catalog_videos += int(match.group(1))
            if state._catalog_total > 0:
                pct = 55 + int((state._catalog_index / state._catalog_total) * 33)
                state.progress = max(state.progress, min(pct, 88))
            return

        match = _RE_TOTAL_VIDEOS.match(text)
        if match:
            state.catalog_videos = int(match.group(1))
            state.stage_details[2] = f"{state.catalog_videos} videos extraídos"
            return

    # Stage 4 metrics
    if state.current_stage == 3:
        if "Saved to: market_report.md" in text:
            state.stage_states[3] = "completed"
            state.stage_details[3] = "market_report.md listo"
            state.progress = 100
            state.progress_label = "Investigación completada"


@dataclass
class WorkspaceSnapshot:
    """Represents validated result files and their provenance relative to the current session."""

    status: str  # none | current | partial | previous | expired | inconsistent | corrupt
    badge_text: str
    tone: str  # neutral | success | accent | warning | error
    message: str
    search_data: dict | None = None
    channel_data: dict | None = None
    research_data: dict | None = None
    report_markdown: str = ""
    report_path: Path | None = None


def _read_json_safe(path: Path):
    if not path.exists():
        return None, False
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file), False
    except (OSError, json.JSONDecodeError):
        return None, True


def _parse_iso_timestamp(data: dict | None) -> datetime | None:
    if not isinstance(data, dict):
        return None
    raw = data.get("collected_at")
    if not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def inspect_workspace_results(
    base_dir: Path,
    run_started_at: datetime | None = None,
    run_outcome: str | None = None,
) -> WorkspaceSnapshot:
    """Inspect result artifacts safely, distinguishing current, previous, partial, expired, or inconsistent data."""
    search_path = base_dir / "search_results.json"
    channel_path = base_dir / "channel_results.json"
    research_path = base_dir / "research_results.json"
    report_path = base_dir / "market_report.md"

    search_data, search_corrupt = _read_json_safe(search_path)
    channel_data, channel_corrupt = _read_json_safe(channel_path)
    research_data, research_corrupt = _read_json_safe(research_path)

    if search_corrupt or channel_corrupt or research_corrupt:
        return WorkspaceSnapshot(
            status="corrupt",
            badge_text="ARCHIVOS DAÑADOS",
            tone="error",
            message="Uno o más archivos JSON de resultados están corruptos o no pudieron leerse.",
        )

    # Current-session filtering: never mix older artifacts from previous runs
    if run_started_at is not None:
        cutoff_epoch = run_started_at.timestamp() - 1.5

        def is_fresh(data):
            ts = _parse_iso_timestamp(data)
            return ts is not None and ts.timestamp() >= cutoff_epoch

        cur_search = search_data if is_fresh(search_data) else None
        cur_channel = channel_data if is_fresh(channel_data) else None
        cur_research = research_data if is_fresh(research_data) else None
        cur_report = ""
        cur_report_path = None
        if report_path.exists() and report_path.stat().st_mtime >= cutoff_epoch:
            cur_report = report_path.read_text(encoding="utf-8")
            cur_report_path = report_path

        if run_outcome == "completed" and cur_search and cur_channel and cur_research and cur_report_path:
            topic = cur_search.get("query", "")
            return WorkspaceSnapshot(
                status="current",
                badge_text="EJECUCIÓN ACTUAL",
                tone="success",
                message=f"Resultados verificados de esta ejecución · Tema: «{topic}».",
                search_data=cur_search,
                channel_data=cur_channel,
                research_data=cur_research,
                report_markdown=cur_report,
                report_path=cur_report_path,
            )

        if run_outcome in ("cancelled", "error"):
            label = "EJECUCIÓN CANCELADA (PARCIAL)" if run_outcome == "cancelled" else "EJECUCIÓN CON ERROR (PARCIAL)"
            return WorkspaceSnapshot(
                status="partial",
                badge_text=label,
                tone="warning" if run_outcome == "cancelled" else "error",
                message="Se muestran únicamente los artefactos generados en esta ejecución antes de detenerse.",
                search_data=cur_search,
                channel_data=cur_channel,
                research_data=cur_research,
                report_markdown=cur_report,
                report_path=cur_report_path,
            )

        # In-progress intermediate snapshot
        return WorkspaceSnapshot(
            status="partial",
            badge_text="EJECUCIÓN EN CURSO",
            tone="accent",
            message="Mostrando resultados parciales de la ejecución actual.",
            search_data=cur_search,
            channel_data=cur_channel,
            research_data=cur_research,
            report_markdown=cur_report,
            report_path=cur_report_path,
        )

    # Startup disk inspection (no active GUI run yet)
    if not any((search_data, channel_data, research_data, report_path.exists())):
        return WorkspaceSnapshot(
            status="none",
            badge_text="SIN RESULTADOS",
            tone="neutral",
            message="Aún no hay investigaciones previas en el directorio.",
        )

    now = datetime.now(timezone.utc)
    ts_search = _parse_iso_timestamp(search_data)
    ts_channel = _parse_iso_timestamp(channel_data)
    ts_research = _parse_iso_timestamp(research_data)

    for ts in (ts_search, ts_channel, ts_research):
        if ts is not None and (now - ts).total_seconds() >= EXPIRATION_SECONDS:
            return WorkspaceSnapshot(
                status="expired",
                badge_text="DATOS CADUCADOS (>30 DÍAS)",
                tone="error",
                message="Los resultados en disco superan los 30 días (política API de YouTube). Ejecuta una nueva investigación.",
            )

    # Check completeness and chronological/ID consistency
    if not (search_data and channel_data and research_data and ts_search and ts_channel and ts_research):
        return WorkspaceSnapshot(
            status="inconsistent",
            badge_text="DATOS PREVIOS INCOMPLETOS",
            tone="warning",
            message="Faltan archivos de una ejecución anterior incompleta. Inicia una nueva investigación.",
            search_data=search_data,
            channel_data=channel_data,
            research_data=research_data,
        )

    if not (ts_search <= ts_channel <= ts_research):
        return WorkspaceSnapshot(
            status="inconsistent",
            badge_text="DATOS PREVIOS INCONSISTENTES",
            tone="warning",
            message="Las fechas de los archivos previos no coinciden con una misma ejecución.",
            search_data=search_data,
            channel_data=channel_data,
            research_data=research_data,
        )

    selected_ids = {c.get("channel_id") for c in channel_data.get("channels", [])}
    catalog_ids = {
        cat.get("channel", {}).get("channel_id")
        for cat in research_data.get("catalogs", [])
    }
    if selected_ids != catalog_ids:
        return WorkspaceSnapshot(
            status="inconsistent",
            badge_text="CATÁLOGOS DESINCRONIZADOS",
            tone="warning",
            message="Los catálogos guardados no coinciden con los canales seleccionados.",
            search_data=search_data,
            channel_data=channel_data,
            research_data=research_data,
        )

    report_md = report_path.read_text(encoding="utf-8") if report_path.exists() else ""
    topic = search_data.get("query", "Sin tema")
    local_ts = ts_research.astimezone().strftime("%Y-%m-%d %H:%M")

    return WorkspaceSnapshot(
        status="previous",
        badge_text=f"DATOS PREVIOS EN DISCO · {local_ts}",
        tone="accent",
        message=f"Mostrando la última investigación guardada en disco («{topic}»). Pulsa INICIAR INVESTIGACIÓN para una nueva.",
        search_data=search_data,
        channel_data=channel_data,
        research_data=research_data,
        report_markdown=report_md,
        report_path=report_path if report_path.exists() else None,
    )


_RE_ISO_DURATION = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")
RESULT_ARTIFACTS = (
    "search_results.json",
    "channel_results.json",
    "research_results.json",
    "market_report.md",
)


def parse_iso_duration(duration_str: str | None) -> tuple[str, int]:
    """Convert a YouTube ISO-8601 duration string into (display_text, total_seconds)."""
    if not duration_str or not isinstance(duration_str, str):
        return "N/A", -1

    match = _RE_ISO_DURATION.match(duration_str.strip())
    if not match:
        return duration_str, -1

    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    total = hours * 3600 + minutes * 60 + seconds

    if hours > 0:
        return f"{hours}:{minutes:02d}:{seconds:02d}", total
    return f"{minutes}:{seconds:02d}", total


def purge_workspace_results(base_dir: Path) -> list[str]:
    """Delete persisted research JSON and Markdown artifacts from disk."""
    removed = []
    for name in RESULT_ARTIFACTS:
        target = base_dir / name
        if target.exists():
            target.unlink()
            removed.append(name)
    return removed


def build_ai_report_prompt(report_markdown: str) -> str:
    """Wrap market_report.md with concise instructions for downstream AI analysis."""
    header = (
        "Actúa como estratega senior de contenido y crecimiento en YouTube.\n"
        "Analiza el siguiente informe de inteligencia de mercado de KitDirector Research Engine y entrega:\n"
        "1. Patrones de títulos, ángulos y promesas presentes en los videos más vistos.\n"
        "2. Diferencias clave entre los videos ganadores y los contraejemplos menos vistos.\n"
        "3. Oportunidades concretas de temas y formatos replicables para competir en este nicho.\n"
        "4. Riesgos o limitaciones metodológicas a tener en cuenta según los datos.\n\n"
        "--- INFORME DE MERCADO ---\n\n"
    )
    return f"{header}{report_markdown}"


RESEARCH_PROFILES = {
    "broad": {
        "id": "broad",
        "title": "Descubrimiento amplio",
        "badge": "",
        "description": "Explora un territorio sin restricciones competitivas excesivas.",
        "competitive": {
            "published_within_days": 180,
            "min_views": 25000,
            "min_subscribers": 0,
            "max_subscribers": None,
            "max_channel_age_days": None,
            "include_unknown_subscribers": False,
            "min_age_days": 7,
        },
        "depth_values": {
            "max_results": 100,
            "page_size": 50,
            "max_pages": 5,
            "max_videos_per_channel": 30,
        },
    },
    "viral": {
        "id": "viral",
        "title": "Oportunidades virales",
        "badge": "Predeterminado",
        "description": "Contenido muy visto publicado por canales pequeños o medianos.",
        "competitive": {
            "published_within_days": 90,
            "min_views": 100000,
            "min_subscribers": 0,
            "max_subscribers": 50000,
            "max_channel_age_days": None,
            "include_unknown_subscribers": False,
            "min_age_days": 7,
        },
        "depth_values": {
            "max_results": 100,
            "page_size": 50,
            "max_pages": 5,
            "max_videos_per_channel": 50,
        },
    },
    "emerging": {
        "id": "emerging",
        "title": "Canales emergentes",
        "badge": "",
        "description": "Creadores recientes y pequeños con tracción destacada.",
        "competitive": {
            "published_within_days": 90,
            "min_views": 25000,
            "min_subscribers": 0,
            "max_subscribers": 10000,
            "max_channel_age_days": 365,
            "include_unknown_subscribers": False,
            "min_age_days": 7,
        },
        "depth_values": {
            "max_results": 100,
            "page_size": 50,
            "max_pages": 5,
            "max_videos_per_channel": 30,
        },
    },
    "recent": {
        "id": "recent",
        "title": "Tendencias recientes",
        "badge": "",
        "description": "Contenido publicado durante el último mes.",
        "competitive": {
            "published_within_days": 30,
            "min_views": 25000,
            "min_subscribers": 0,
            "max_subscribers": None,
            "max_channel_age_days": None,
            "include_unknown_subscribers": False,
            "min_age_days": 7,
        },
        "depth_values": {
            "max_results": 100,
            "page_size": 50,
            "max_pages": 5,
            "max_videos_per_channel": 30,
        },
    },
}

DEPTH_LEVELS = {
    "quick": {
        "id": "quick",
        "title": "Rápida",
        "badge": "",
        "summary": "25/consulta · 1 pág · 15 videos/canal",
        "max_results": 25,
        "page_size": 25,
        "max_pages": 1,
        "max_videos_per_channel": 15,
    },
    "standard": {
        "id": "standard",
        "title": "Estándar",
        "badge": "Predeterminada",
        "summary": "100/consulta · 5 págs · 50 videos/canal",
        "max_results": 100,
        "page_size": 50,
        "max_pages": 5,
        "max_videos_per_channel": 50,
    },
    "deep": {
        "id": "deep",
        "title": "Profunda",
        "badge": "",
        "summary": "250/consulta · 10 págs · 50 videos/canal",
        "max_results": 250,
        "page_size": 50,
        "max_pages": 10,
        "max_videos_per_channel": 50,
    },
}

LANGUAGE_LABELS = {
    "es": "en español",
    "en": "en inglés",
    "pt": "en portugués",
}

DURATION_LABELS = {
    "any": "de cualquier duración",
    "short": "cortos (< 4 min)",
    "medium": "de 4 a 20 min",
    "long": "largos (> 20 min)",
}


def apply_profile(config: dict, profile_id: str) -> dict:
    """Apply a competitive research profile and its initial depth without inheriting stale filters."""
    profile = RESEARCH_PROFILES.get(profile_id)
    if profile is None:
        return copy.deepcopy(config)

    updated = copy.deepcopy(config)
    comp = profile["competitive"]
    depth = profile["depth_values"]

    updated["search"]["published_within_days"] = comp["published_within_days"]
    updated["search"]["max_results"] = depth["max_results"]
    updated["search"]["page_size"] = depth["page_size"]
    updated["search"]["max_pages"] = depth["max_pages"]
    updated["research"]["max_videos_per_channel"] = depth["max_videos_per_channel"]

    updated["filters"]["min_views"] = comp["min_views"]
    updated["filters"]["min_subscribers"] = comp["min_subscribers"]
    updated["filters"]["max_subscribers"] = comp["max_subscribers"]
    updated["filters"]["max_channel_age_days"] = comp["max_channel_age_days"]
    updated["filters"]["include_unknown_subscribers"] = comp["include_unknown_subscribers"]
    updated["filters"]["min_age_days"] = comp["min_age_days"]
    return updated


def apply_depth(config: dict, depth_id: str) -> dict:
    """Apply a research depth preset without altering competitive or discovery filters."""
    level = DEPTH_LEVELS.get(depth_id)
    if level is None:
        return copy.deepcopy(config)

    updated = copy.deepcopy(config)
    updated["search"]["max_results"] = level["max_results"]
    updated["search"]["page_size"] = level["page_size"]
    updated["search"]["max_pages"] = level["max_pages"]
    updated["research"]["max_videos_per_channel"] = level["max_videos_per_channel"]
    return updated


def detect_profile_id(config: dict) -> str:
    """Identify which built-in competitive profile matches the current filters, or 'custom'."""
    s = config.get("search", {})
    f = config.get("filters", {})

    for profile_id, profile in RESEARCH_PROFILES.items():
        comp = profile["competitive"]
        if (
            s.get("published_within_days") == comp["published_within_days"]
            and f.get("min_views") == comp["min_views"]
            and (f.get("min_subscribers") or 0) == (comp["min_subscribers"] or 0)
            and f.get("max_subscribers") == comp["max_subscribers"]
            and f.get("max_channel_age_days") == comp["max_channel_age_days"]
            and bool(f.get("include_unknown_subscribers", False)) == comp["include_unknown_subscribers"]
            and f.get("min_age_days", 7) == comp["min_age_days"]
        ):
            return profile_id
    return "custom"


def detect_depth_id(config: dict) -> str:
    """Identify which built-in depth preset matches the current volume parameters, or 'custom'."""
    s = config.get("search", {})
    r = config.get("research", {})

    for depth_id, level in DEPTH_LEVELS.items():
        if (
            s.get("max_results") == level["max_results"]
            and s.get("max_pages") == level["max_pages"]
            and s.get("page_size") == level["page_size"]
            and r.get("max_videos_per_channel") == level["max_videos_per_channel"]
        ):
            return depth_id
    return "custom"


def normalize_queries(primary: str, related_raw: str) -> dict:
    """Strip blank lines and duplicates across primary and related search queries."""
    primary_clean = primary.strip()
    seen = set()
    related_clean = []
    duplicates = 0

    for line in related_raw.splitlines():
        item = line.strip()
        if not item:
            continue
        if item == primary_clean or item in seen:
            duplicates += 1
            continue
        seen.add(item)
        related_clean.append(item)

    effective = [primary_clean] + related_clean if primary_clean else list(related_clean)
    return {
        "primary": primary_clean,
        "related": related_clean,
        "effective": effective,
        "duplicates_removed": duplicates,
    }


def build_research_plan_summary(
    config: dict,
    *,
    profile_label: str | None = None,
    topic_mismatch: bool = False,
) -> dict:
    """Translate effective config into an honest natural-language plan summary and warnings."""
    s = config["search"]
    r = config["research"]
    f = config["filters"]

    primary = s.get("query", "").strip()
    related = [q.strip() for q in s.get("queries", []) if isinstance(q, str) and q.strip()]
    effective_queries = list(dict.fromkeys(([primary] if primary else []) + related))

    n_queries = len(effective_queries)
    max_results = s.get("max_results", 100)
    max_pages = s.get("max_pages", 5)
    max_cat = r.get("max_videos_per_channel", 50)

    max_target_videos = n_queries * max_results
    max_search_requests = n_queries * max_pages

    prof_id = detect_profile_id(config)
    depth_id = detect_depth_id(config)
    prof_name = profile_label or (
        RESEARCH_PROFILES[prof_id]["title"] if prof_id in RESEARCH_PROFILES else "Personalizado"
    )
    depth_name = DEPTH_LEVELS[depth_id]["title"] if depth_id in DEPTH_LEVELS else "Personalizada"

    lang_code = s.get("language")
    lang_phrase = (
        LANGUAGE_LABELS.get(lang_code.lower(), f"en idioma «{lang_code}»")
        if lang_code
        else "en cualquier idioma"
    )
    dur_phrase = DURATION_LABELS.get(s.get("duration", "any"), "")
    days = s.get("published_within_days")
    period_phrase = (
        f"publicados durante los últimos {days} días"
        if days is not None
        else "sin límite de fecha de publicación"
    )

    max_subs = f.get("max_subscribers")
    min_subs = f.get("min_subscribers")
    if max_subs is not None and min_subs:
        subs_phrase = f"con entre {min_subs:,} y {max_subs:,} suscriptores"
    elif max_subs is not None:
        subs_phrase = f"de hasta {max_subs:,} suscriptores"
    elif min_subs:
        subs_phrase = f"de al menos {min_subs:,} suscriptores"
    else:
        subs_phrase = "de cualquier tamaño"

    max_ch_age = f.get("max_channel_age_days")
    ch_age_phrase = f" (creados hace ≤ {max_ch_age:,} días)" if max_ch_age is not None else ""

    min_views = f.get("min_views", 0)
    views_phrase = (
        f"que tengan al menos un video descubierto con {min_views:,} visualizaciones"
        if min_views > 0
        else "sin mínimo de visualizaciones en el video descubierto"
    )

    paragraph = (
        f"Buscaremos videos {lang_phrase} {dur_phrase} {period_phrase}. "
        f"Seleccionaremos canales {subs_phrase}{ch_age_phrase} {views_phrase}."
    )

    bullets = [
        f"Hasta {max_target_videos:,} videos objetivo antes de deduplicar (el total real depende de YouTube y del idioma).",
        f"Hasta {max_search_requests} solicitudes de búsqueda (límite máximo; se detiene antes si alcanza el objetivo).",
        f"Hasta {max_cat} publicaciones recientes por cada canal seleccionado.",
    ]

    warnings = []
    if topic_mismatch and related:
        warnings.append("Cambiaste la temática principal pero aún permanecen consultas relacionadas anteriores.")
    if primary and not related:
        warnings.append("La temática principal no tiene consultas relacionadas; se ejecutará solo 1 búsqueda.")
    if n_queries >= 6:
        warnings.append(f"Cantidad elevada de consultas ({n_queries}): aumentará el tiempo y el uso de cuota.")
    if max_search_requests >= 30:
        warnings.append(
            f"Consumo potencial alto: hasta {max_search_requests} solicitudes de búsqueda (~{max_search_requests * 100:,} uds máx.)."
        )
    is_restrictive = (
        (min_views >= 250_000 and max_subs is not None and max_subs <= 50_000)
        or (max_subs is not None and max_subs <= 10_000 and min_views >= 100_000)
        or (days is not None and days <= 14 and min_views >= 100_000)
        or (max_ch_age is not None and max_ch_age <= 180 and min_views >= 100_000)
    )
    if is_restrictive:
        warnings.append("Filtros muy restrictivos: es posible que pocos o ningún canal cumplan todos los criterios.")

    return {
        "topic": primary or "(Sin temática)",
        "queries_count": n_queries,
        "effective_queries": effective_queries,
        "profile_name": prof_name,
        "depth_name": depth_name,
        "paragraph": paragraph,
        "bullets": bullets,
        "warnings": warnings,
        "max_target_videos": max_target_videos,
        "max_search_requests": max_search_requests,
    }


def parse_imported_json(raw_text: str) -> dict:
    """Parse pasted JSON (stripping optional markdown fences) and validate against config.py."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    if not cleaned:
        raise ValueError("El texto JSON está vacío.")

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as err:
        raise ValueError(f"JSON inválido: {err}")

    if not isinstance(parsed, dict):
        raise ValueError("La configuración debe ser un objeto JSON raíz.")

    # Fill optional legacy duration keys if omitted by an AI assistant
    filters = parsed.get("filters")
    if isinstance(filters, dict):
        filters.setdefault("min_duration_seconds", None)
        filters.setdefault("max_duration_seconds", None)
        filters.setdefault("min_subscribers", 0)
        filters.setdefault("max_channel_age_days", None)
        filters.setdefault("include_unknown_subscribers", False)
        filters.setdefault("min_age_days", 7)

    search = parsed.get("search")
    if isinstance(search, dict):
        search.setdefault("queries", [])
        search.setdefault("strict_language", True)
        search.setdefault("include_unknown_language", True)
        search.setdefault("page_size", min(50, int(search.get("max_results", 50) or 50)))
        search.setdefault("max_pages", 5)

    return validate_config(parsed)


PROFILES_FILENAME = "profiles.json"


def load_custom_profiles(base_dir: Path) -> dict[str, dict]:
    """Load locally saved custom configuration profiles from profiles.json."""
    path = base_dir / PROFILES_FILENAME
    if not path.exists():
        return {}
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_custom_profile(base_dir: Path, name: str, config: dict) -> dict[str, dict]:
    """Validate and save a named custom profile to profiles.json."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("El nombre del perfil no puede estar vacío.")
    validated = validate_config(copy.deepcopy(config))
    profiles = load_custom_profiles(base_dir)
    profiles[clean_name] = validated
    path = base_dir / PROFILES_FILENAME
    with path.open("w", encoding="utf-8") as file:
        json.dump(profiles, file, indent=4, ensure_ascii=False)
    return profiles


def delete_custom_profile(base_dir: Path, name: str) -> dict[str, dict]:
    """Remove a saved custom profile from profiles.json."""
    profiles = load_custom_profiles(base_dir)
    profiles.pop(name, None)
    path = base_dir / PROFILES_FILENAME
    with path.open("w", encoding="utf-8") as file:
        json.dump(profiles, file, indent=4, ensure_ascii=False)
    return profiles

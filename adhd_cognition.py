"""
CodexOmega — ADHD Cognition Module
A divergent-associative processing system that operates as a separate
cognitive pathway alongside the main system. Like ADHD, it:
- Runs its OWN separate processing streams
- Has its OWN volatile RAM cache (Downloaded RAM concept)
- Maintains associative breadcrumbs for recovery
- Features cognitive drift with bounded convergence
- Integrates with QRen for encoding/archival of insights
- Can reference main system but runs independently

Sources:
- adhd_cognition_companion.md (core design)
- downloaded_ram_codex_insight.md (volatile RAM layer)
- downloaded_ram_optimization_companion.md (optimization patterns)
- codex_ram_cache.md (RamCache subsystem)
"""
import json, uuid, time, random, hashlib, zlib, base64
from datetime import datetime
from dataclasses import dataclass, field
from typing import Any, Optional
from collections import deque


# ═══════════════════════════════════════════════════════════════
# SECTION 1: ADHD DOWNLOADED RAM — Volatile High-Speed Memory
# Separate from main system RAM. Ephemeral, reflective, recombinant.
# Source: downloaded_ram_codex_insight.md + codex_ram_cache.md
# ═══════════════════════════════════════════════════════════════

@dataclass
class RAMEntry:
    """Single volatile memory entry in ADHD RAM."""
    entry_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    content: Any = None
    source_system: str = "adhd"       # Where it was pulled from
    heuristic_type: str = "data"      # data | judgment | model | kernel
    emotional_weight: float = 0.0     # -1.0 (negative) to 1.0 (positive)
    interest_level: float = 0.5       # 0=boring, 1=hyperfocus
    created_at: float = field(default_factory=time.time)
    expires_at: float = None          # Auto-purge time (None = manual only)
    anchored: bool = False            # If True, won't auto-expire
    access_count: int = 0
    tags: list = field(default_factory=list)


class ADHDDownloadedRAM:
    """
    Volatile, localized, high-speed memory layer for ADHD processing.
    Drawn from long-term systems, exists for fast reversible simulations.
    Non-destructive: cannot overwrite core systems.
    Expirable: auto-purges unless anchored.
    """
    def __init__(self, max_entries: int = 200, default_ttl: float = 300.0):
        self.entries: dict[str, RAMEntry] = {}
        self.max_entries = max_entries
        self.default_ttl = default_ttl  # seconds
        self.access_log: deque = deque(maxlen=500)
        self.purge_count = 0
        self._created = datetime.utcnow().isoformat()
    
    def pull(self, content: Any, source: str = "adhd", heuristic_type: str = "data",
             emotional_weight: float = 0.0, interest: float = 0.5, tags: list = None,
             ttl: float = None, anchor: bool = False) -> RAMEntry:
        """Pull Phase: Cache content into Downloaded RAM."""
        self._auto_purge()
        if len(self.entries) >= self.max_entries:
            self._evict_least_interesting()
        
        entry = RAMEntry(
            content=content, source_system=source, heuristic_type=heuristic_type,
            emotional_weight=emotional_weight, interest_level=interest,
            expires_at=time.time() + (ttl or self.default_ttl) if not anchor else None,
            anchored=anchor, tags=tags or [])
        self.entries[entry.entry_id] = entry
        self.access_log.append({"action": "pull", "id": entry.entry_id, "time": time.time()})
        return entry
    
    def access(self, entry_id: str) -> Optional[RAMEntry]:
        """Access RAM entry, updating access count and refreshing TTL."""
        entry = self.entries.get(entry_id)
        if entry:
            entry.access_count += 1
            if entry.expires_at and not entry.anchored:
                entry.expires_at = time.time() + self.default_ttl  # Refresh on access
            self.access_log.append({"action": "access", "id": entry_id, "time": time.time()})
        return entry
    
    def anchor(self, entry_id: str) -> bool:
        """Anchor an entry to prevent auto-expiry (promote to persistent)."""
        entry = self.entries.get(entry_id)
        if entry:
            entry.anchored = True
            entry.expires_at = None
            return True
        return False
    
    def search(self, query: str = None, tags: list = None, min_interest: float = 0.0) -> list:
        """Search RAM by content, tags, or interest threshold."""
        self._auto_purge()
        results = []
        for e in self.entries.values():
            if min_interest > 0 and e.interest_level < min_interest:
                continue
            if tags and not any(t in e.tags for t in tags):
                continue
            if query and query.lower() not in json.dumps(e.content).lower():
                continue
            results.append(e)
        return sorted(results, key=lambda x: x.interest_level, reverse=True)
    
    def get_hot_items(self, count: int = 5) -> list:
        """Get highest-interest items (hyperfocus candidates)."""
        return sorted(self.entries.values(), key=lambda e: e.interest_level * (e.access_count + 1), reverse=True)[:count]
    
    def dump_for_export(self) -> dict:
        """Capture Phase: Export RAM state for QRen archival."""
        return {
            "ram_type": "adhd_downloaded_ram",
            "exported_at": datetime.utcnow().isoformat(),
            "entry_count": len(self.entries),
            "anchored_count": sum(1 for e in self.entries.values() if e.anchored),
            "entries": {eid: {"content": e.content, "source": e.source_system,
                              "interest": e.interest_level, "emotional_weight": e.emotional_weight,
                              "anchored": e.anchored, "tags": e.tags, "access_count": e.access_count}
                        for eid, e in self.entries.items()}
        }
    
    def _auto_purge(self):
        now = time.time()
        expired = [eid for eid, e in self.entries.items()
                   if e.expires_at and e.expires_at < now and not e.anchored]
        for eid in expired:
            del self.entries[eid]
            self.purge_count += 1
    
    def _evict_least_interesting(self):
        if not self.entries: return
        unanchored = [(eid, e) for eid, e in self.entries.items() if not e.anchored]
        if unanchored:
            victim = min(unanchored, key=lambda x: x[1].interest_level)
            del self.entries[victim[0]]
            self.purge_count += 1
    
    def stats(self) -> dict:
        return {
            "total_entries": len(self.entries),
            "anchored": sum(1 for e in self.entries.values() if e.anchored),
            "volatile": sum(1 for e in self.entries.values() if not e.anchored),
            "avg_interest": sum(e.interest_level for e in self.entries.values()) / max(len(self.entries), 1),
            "purge_count": self.purge_count,
            "max_capacity": self.max_entries,
        }


# ═══════════════════════════════════════════════════════════════
# SECTION 2: COGNITIVE DRIFT ENGINE
# Source: adhd_cognition_companion.md — Cognitive Drift Engine
# Tracks conceptual distance, maintains breadcrumbs, allows recovery
# ═══════════════════════════════════════════════════════════════

@dataclass
class DriftBreadcrumb:
    crumb_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    concept: str = ""
    distance_from_origin: float = 0.0
    timestamp: float = field(default_factory=time.time)
    emotional_tone: float = 0.0   # -1 to 1
    was_productive: bool = True


class CognitiveDriftEngine:
    """
    Tracks conceptual distance between origin focus and current processing.
    Maintains associative breadcrumbs for recovery and backtracking.
    """
    def __init__(self, max_drift: float = 10.0, convergence_threshold: float = 0.8):
        self.origin: str = ""
        self.current_focus: str = ""
        self.drift_distance: float = 0.0
        self.max_drift = max_drift
        self.convergence_threshold = convergence_threshold
        self.breadcrumbs: list[DriftBreadcrumb] = []
        self.convergence_history: list[float] = []
    
    def set_origin(self, concept: str):
        self.origin = concept
        self.current_focus = concept
        self.drift_distance = 0.0
        self.breadcrumbs = [DriftBreadcrumb(concept=concept)]
    
    def drift(self, new_concept: str, forced_distance: float = None) -> dict:
        """Allow cognitive drift to a new concept."""
        if forced_distance is not None:
            distance = forced_distance
        else:
            # Estimate conceptual distance via character overlap heuristic
            overlap = len(set(self.current_focus.lower().split()) & set(new_concept.lower().split()))
            total = max(len(set(self.current_focus.lower().split()) | set(new_concept.lower().split())), 1)
            distance = 1.0 - (overlap / total)
        
        self.drift_distance += distance
        crumb = DriftBreadcrumb(concept=new_concept, distance_from_origin=self.drift_distance)
        self.breadcrumbs.append(crumb)
        self.current_focus = new_concept
        
        # Check drift bounds
        bounded = self.drift_distance <= self.max_drift
        return {
            "new_focus": new_concept,
            "drift_distance": self.drift_distance,
            "max_drift": self.max_drift,
            "within_bounds": bounded,
            "breadcrumbs_count": len(self.breadcrumbs),
            "warning": None if bounded else "DRIFT LIMIT APPROACHING — consider convergence",
        }
    
    def converge(self, target: str = None) -> dict:
        """Attempt to converge back toward origin or specific target."""
        target = target or self.origin
        # Iterate backward through breadcrumbs to find path back
        path_back = []
        for crumb in reversed(self.breadcrumbs):
            path_back.append(crumb.concept)
            if crumb.concept == target:
                break
        
        old_distance = self.drift_distance
        self.drift_distance = max(0, self.drift_distance * 0.3)  # Partial convergence
        self.current_focus = target
        self.convergence_history.append(self.drift_distance)
        
        return {
            "converged_to": target,
            "old_distance": old_distance,
            "new_distance": self.drift_distance,
            "path_back_length": len(path_back),
            "convergence_ratio": 1.0 - (self.drift_distance / max(old_distance, 0.001)),
        }
    
    def get_trail(self) -> list:
        return [{"concept": c.concept, "distance": c.distance_from_origin,
                 "productive": c.was_productive} for c in self.breadcrumbs]


# ═══════════════════════════════════════════════════════════════
# SECTION 3: PROMPT RANDOMIZER & INSPIRATION STREAMS
# Source: adhd_cognition_companion.md — Prompt Randomizer Node
# ═══════════════════════════════════════════════════════════════

class PromptRandomizer:
    """
    Generates divergent self-prompts based on input.
    Random seed + interpretation → divergent inspiration streams.
    """
    MODALITIES = ["linguistic", "visual", "auditory", "kinesthetic", "abstract", "emotional"]
    TRANSFORMS = [
        "What if {concept} were the opposite?",
        "How would {concept} look as a color?",
        "If {concept} were music, what genre?",
        "What's the emotional core of {concept}?",
        "Combine {concept} with something completely unrelated.",
        "What would {concept} look like in 100 years?",
        "Break {concept} into its smallest pieces.",
        "What's the mirror image of {concept}?",
        "How does {concept} feel physically?",
        "What smell does {concept} evoke?",
        "If {concept} were a rune, which one?",
        "What's the shadow side of {concept}?",
    ]
    
    def generate_prompts(self, concept: str, count: int = 3, seed: int = None) -> list:
        if seed is not None:
            random.seed(seed)
        
        prompts = []
        for _ in range(count):
            template = random.choice(self.TRANSFORMS)
            modality = random.choice(self.MODALITIES)
            prompts.append({
                "prompt": template.format(concept=concept),
                "modality": modality,
                "divergence_level": random.uniform(0.3, 1.0),
                "seed": seed,
            })
        return prompts
    
    def cross_pollinate(self, concepts: list) -> list:
        """Cross-pollinate between multiple concepts for associative leaps."""
        results = []
        for i in range(len(concepts)):
            for j in range(i + 1, len(concepts)):
                results.append({
                    "fusion": f"{concepts[i]} × {concepts[j]}",
                    "prompt": f"What emerges when {concepts[i]} meets {concepts[j]}?",
                    "tension": random.uniform(0.1, 1.0),
                    "modality": random.choice(self.MODALITIES),
                })
        return results


# ═══════════════════════════════════════════════════════════════
# SECTION 4: ABSTRACT COMPRESSION & RECONNECTION
# Source: adhd_cognition_companion.md — Abstract Compression Layer
# ═══════════════════════════════════════════════════════════════

class AbstractCompressor:
    """
    Reduces unrelated-seeming data into relational core signals.
    Tests for pattern emergence across semantically dissimilar inputs.
    """
    def compress(self, inputs: list) -> dict:
        """Extract common relational signals from diverse inputs."""
        if not inputs: return {"error": "no inputs"}
        
        # Word-level overlap analysis
        all_words = [set(str(inp).lower().split()) for inp in inputs]
        if not all_words: return {"core_signal": "empty", "connections": []}
        
        # Find common threads
        common = all_words[0]
        for ws in all_words[1:]:
            common = common & ws
        
        # Unique contributions per input
        unique_per_input = []
        for i, ws in enumerate(all_words):
            unique = ws - common
            unique_per_input.append({"input_index": i, "unique_concepts": list(unique)[:10]})
        
        # Pattern emergence test
        all_flat = set()
        for ws in all_words:
            all_flat.update(ws)
        
        emergence_score = len(common) / max(len(all_flat), 1)
        
        return {
            "core_signal": list(common)[:10] if common else ["no_common_thread"],
            "emergence_score": emergence_score,
            "unique_contributions": unique_per_input,
            "total_concepts": len(all_flat),
            "pattern_detected": emergence_score > 0.1,
            "compression_ratio": len(common) / max(sum(len(ws) for ws in all_words), 1),
        }
    
    def reconnect(self, compressed: dict, new_input: str) -> dict:
        """Test if new input connects to previously compressed patterns."""
        core = set(compressed.get("core_signal", []))
        new_words = set(new_input.lower().split())
        overlap = core & new_words
        connection_strength = len(overlap) / max(len(core), 1) if core else 0
        return {
            "connects": connection_strength > 0.2,
            "connection_strength": connection_strength,
            "shared_signals": list(overlap),
            "new_unique": list(new_words - core)[:10],
        }


# ═══════════════════════════════════════════════════════════════
# SECTION 5: META-FOCUS OVERSEER THREAD
# Source: adhd_cognition_companion.md — Overseer Thread (Meta-Focus)
# ═══════════════════════════════════════════════════════════════

class MetaFocusOverseer:
    """
    Keeps track of intentionality. Acts as filter to modulate or suppress
    runaway cognitive trails. Prevents thought loops and emotional overload.
    """
    def __init__(self, loop_threshold: int = 3, overload_threshold: float = 0.9):
        self.intention_stack: list[str] = []
        self.loop_detector: dict[str, int] = {}
        self.loop_threshold = loop_threshold
        self.overload_threshold = overload_threshold
        self.interventions: list[dict] = []
    
    def set_intention(self, intention: str):
        self.intention_stack.append(intention)
    
    def check_loop(self, current_concept: str) -> dict:
        """Detect thought loops."""
        self.loop_detector[current_concept] = self.loop_detector.get(current_concept, 0) + 1
        is_loop = self.loop_detector[current_concept] >= self.loop_threshold
        if is_loop:
            intervention = {
                "type": "loop_break",
                "concept": current_concept,
                "count": self.loop_detector[current_concept],
                "recommendation": f"Breaking loop on '{current_concept}' — consider new angle or return to origin",
                "timestamp": datetime.utcnow().isoformat(),
            }
            self.interventions.append(intervention)
        return {"is_loop": is_loop, "repetition_count": self.loop_detector[current_concept]}
    
    def check_overload(self, emotional_intensity: float, cognitive_load: float) -> dict:
        """Check for emotional or cognitive overload."""
        combined = (emotional_intensity + cognitive_load) / 2
        overloaded = combined > self.overload_threshold
        if overloaded:
            intervention = {
                "type": "overload_dampener",
                "intensity": combined,
                "recommendation": "Reduce processing scope — activate grounding sequence",
                "timestamp": datetime.utcnow().isoformat(),
            }
            self.interventions.append(intervention)
        return {"overloaded": overloaded, "combined_load": combined, "threshold": self.overload_threshold}
    
    def alignment_check(self, current_focus: str) -> dict:
        """Check if current focus aligns with stated intention."""
        if not self.intention_stack:
            return {"aligned": True, "reason": "no intention set"}
        current_intent = self.intention_stack[-1]
        # Simple word overlap check
        overlap = len(set(current_focus.lower().split()) & set(current_intent.lower().split()))
        total = max(len(set(current_focus.lower().split()) | set(current_intent.lower().split())), 1)
        alignment = overlap / total
        return {"aligned": alignment > 0.15, "alignment_score": alignment,
                "current_intention": current_intent, "current_focus": current_focus}


# ═══════════════════════════════════════════════════════════════
# SECTION 6: NEUROQUIRK EMULATION (Optional)
# Source: adhd_cognition_companion.md — Neuroquirk Emulation Modules
# ═══════════════════════════════════════════════════════════════

class NeuroquirkEmulator:
    """
    Simulates semi-random intensity tagging, controlled oscillations
    in interest/impulse/distractibility, and emotional-resonance carryover.
    """
    def __init__(self):
        self.interest_oscillation = 0.5
        self.impulse_level = 0.3
        self.distractibility = 0.4
        self.emotional_carryover = 0.0
        self.tick_count = 0
    
    def tick(self) -> dict:
        """Advance one processing tick — oscillate quirk parameters."""
        self.tick_count += 1
        # Natural oscillation
        self.interest_oscillation += random.uniform(-0.15, 0.15)
        self.interest_oscillation = max(0, min(1, self.interest_oscillation))
        
        self.impulse_level += random.uniform(-0.1, 0.1)
        self.impulse_level = max(0, min(1, self.impulse_level))
        
        self.distractibility += random.uniform(-0.08, 0.08)
        self.distractibility = max(0, min(1, self.distractibility))
        
        # Emotional carryover decays
        self.emotional_carryover *= 0.9
        
        return {
            "tick": self.tick_count,
            "interest": round(self.interest_oscillation, 3),
            "impulse": round(self.impulse_level, 3),
            "distractibility": round(self.distractibility, 3),
            "emotional_carryover": round(self.emotional_carryover, 3),
            "hyperfocus_possible": self.interest_oscillation > 0.8 and self.distractibility < 0.3,
        }
    
    def inject_emotion(self, intensity: float):
        """Inject emotional event (positive or negative)."""
        self.emotional_carryover += intensity
        self.emotional_carryover = max(-1, min(1, self.emotional_carryover))
        # Emotional events spike interest and impulse
        self.interest_oscillation = min(1, self.interest_oscillation + abs(intensity) * 0.3)
        self.impulse_level = min(1, self.impulse_level + abs(intensity) * 0.2)


# ═══════════════════════════════════════════════════════════════
# SECTION 7: ADHD COGNITION ENGINE (Master Orchestrator)
# ═══════════════════════════════════════════════════════════════

class ADHDCognitionEngine:
    """
    Complete ADHD-inspired divergent processing system.
    Operates independently from main CodexOmega system.
    Has its own RAM, drift tracking, and processing pipeline.
    Can reference main system QRen for archival but runs separately.
    """
    def __init__(self, ram_max_entries: int = 200, ram_ttl: float = 300.0):
        self.ram = ADHDDownloadedRAM(max_entries=ram_max_entries, default_ttl=ram_ttl)
        self.drift = CognitiveDriftEngine()
        self.randomizer = PromptRandomizer()
        self.compressor = AbstractCompressor()
        self.overseer = MetaFocusOverseer()
        self.neuroquirk = NeuroquirkEmulator()
        self._created = datetime.utcnow().isoformat()
        self._main_system_ref = None  # Optional reference to main CodexOmega
    
    def attach_main_system(self, main_system):
        """Optionally attach reference to main CodexOmega for QRen archival."""
        self._main_system_ref = main_system
    
    # ─── Full ADHD Processing Pipeline ───
    def process(self, input_data: str, context: dict = None) -> dict:
        """
        Full ADHD divergent processing pipeline:
        1. Pull input into ADHD RAM
        2. Set origin for drift tracking
        3. Generate divergent prompts
        4. Tick neuroquirk state
        5. Check overseer for loops/overload
        6. Compress insights
        7. Return divergent results
        """
        context = context or {}
        t0 = time.time()
        
        # 1. Pull into ADHD RAM
        interest = random.uniform(0.3, 1.0)  # ADHD interest is variable
        ram_entry = self.ram.pull(input_data, source="input", interest=interest,
                                  emotional_weight=context.get("emotional_weight", 0.0),
                                  tags=context.get("tags", ["input"]))
        
        # 2. Set drift origin
        self.drift.set_origin(input_data[:50])
        
        # 3. Generate divergent prompts
        prompts = self.randomizer.generate_prompts(input_data, count=3)
        
        # 4. Tick neuroquirk
        quirk_state = self.neuroquirk.tick()
        
        # 5. Process each prompt through drift
        drift_results = []
        for prompt in prompts:
            drift_result = self.drift.drift(prompt["prompt"][:50])
            drift_results.append(drift_result)
            
            # Store in RAM if interesting enough
            if prompt["divergence_level"] > 0.6:
                self.ram.pull(prompt["prompt"], source="divergent",
                             interest=prompt["divergence_level"],
                             tags=["divergent", prompt["modality"]])
        
        # 6. Overseer checks
        loop_check = self.overseer.check_loop(input_data[:30])
        overload_check = self.overseer.check_overload(
            abs(context.get("emotional_weight", 0.0)),
            len(self.ram.entries) / self.ram.max_entries)
        alignment = self.overseer.alignment_check(self.drift.current_focus)
        
        # 7. Compress all insights
        all_concepts = [input_data] + [p["prompt"] for p in prompts]
        compression = self.compressor.compress(all_concepts)
        
        # 8. Convergence attempt if drifted too far
        convergence = None
        if self.drift.drift_distance > self.drift.max_drift * 0.7:
            convergence = self.drift.converge()
        
        elapsed = (time.time() - t0) * 1000
        
        return {
            "engine": "adhd_cognition",
            "input": input_data[:100],
            "ram_entry_id": ram_entry.entry_id,
            "divergent_prompts": prompts,
            "drift_trail": self.drift.get_trail(),
            "quirk_state": quirk_state,
            "loop_status": loop_check,
            "overload_status": overload_check,
            "alignment": alignment,
            "compression": compression,
            "convergence": convergence,
            "hyperfocus_available": quirk_state.get("hyperfocus_possible", False),
            "ram_stats": self.ram.stats(),
            "elapsed_ms": round(elapsed, 2),
        }
    
    def hyperfocus(self, topic: str, depth: int = 5) -> dict:
        """Enter hyperfocus mode on a specific topic — deep dive."""
        self.drift.set_origin(topic)
        self.overseer.set_intention(f"Deep focus on: {topic}")
        
        results = []
        for i in range(depth):
            # Each iteration goes deeper
            prompts = self.randomizer.generate_prompts(topic, count=1, seed=i)
            self.neuroquirk.inject_emotion(0.3)  # Hyperfocus = emotional engagement
            quirk = self.neuroquirk.tick()
            
            entry = self.ram.pull(prompts[0]["prompt"], source="hyperfocus",
                                  interest=0.9 + (i * 0.02), anchor=(i >= depth - 2),
                                  tags=["hyperfocus", topic[:20]])
            results.append({
                "depth": i + 1, "insight": prompts[0]["prompt"],
                "interest": quirk["interest"], "anchored": entry.anchored})
        
        return {"mode": "hyperfocus", "topic": topic, "depth": depth,
                "insights": results, "ram_stats": self.ram.stats()}
    
    def archive_to_qren(self) -> dict:
        """Archive current ADHD RAM state to QRen (if main system attached)."""
        dump = self.ram.dump_for_export()
        if self._main_system_ref and hasattr(self._main_system_ref, 'qren_coder'):
            result = self._main_system_ref.qren_coder.encode(
                dump, "adhd_ram_archive", "amorphous",
                {"source": "adhd_cognition", "entries": len(dump["entries"])})
            return {"archived": True, "archive_id": result.get("archive_id"), "entries": len(dump["entries"])}
        # Standalone encoding
        data_bytes = json.dumps(dump).encode()
        compressed = zlib.compress(data_bytes)
        encoded = base64.b64encode(compressed).decode()
        return {"archived": True, "standalone": True,
                "encoded_size": len(encoded), "entries": len(dump["entries"]),
                "data": encoded[:200] + "..." if len(encoded) > 200 else encoded}
    
    def get_status(self) -> dict:
        return {
            "engine": "ADHDCognitionEngine",
            "created": self._created,
            "ram": self.ram.stats(),
            "drift": {"origin": self.drift.origin, "current": self.drift.current_focus,
                      "distance": self.drift.drift_distance, "breadcrumbs": len(self.drift.breadcrumbs)},
            "overseer": {"intentions": len(self.overseer.intention_stack),
                         "interventions": len(self.overseer.interventions)},
            "neuroquirk": {"ticks": self.neuroquirk.tick_count,
                           "interest": self.neuroquirk.interest_oscillation,
                           "impulse": self.neuroquirk.impulse_level},
            "main_system_attached": self._main_system_ref is not None,
        }

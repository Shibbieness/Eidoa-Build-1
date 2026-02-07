"""
CodexOmega — Eidoa Module: Main Entry Point
Can run standalone or be imported into main CodexOmega.
Eidoa can launch the main system from within her standalone build.
"""
import os, sys, json, argparse, tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eidoa_core import EidoaCore
from runic_engine import RunicEngine, TranslationDirection
from adhd_cognition import ADHDCognitionEngine
from zip_to_pdf import convert_zip_to_pdf, ConversionOptions

try:
    from flask import Flask, request, jsonify, send_file
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False


class EidoaSystem:
    """Master orchestrator for the Eidoa module."""
    def __init__(self, standalone=True):
        self.eidoa = EidoaCore(standalone=standalone)
        self.runic = RunicEngine()
        self.adhd = ADHDCognitionEngine()
        self.eidoa.attach_runic_engine(self.runic)
        self.eidoa.attach_adhd_engine(self.adhd)
        self._standalone = standalone
        self._created = datetime.utcnow().isoformat()

    def launch_main_codexomega(self, config=None):
        result = self.eidoa.launch_main_system(config)
        if self.eidoa._main_system:
            self.adhd.attach_main_system(self.eidoa._main_system)
        return result

    def get_full_status(self):
        return {
            "eidoa": self.eidoa.get_status(),
            "runic": self.runic.get_status(),
            "adhd": self.adhd.get_status(),
            "standalone": self._standalone,
            "main_available": self.eidoa._main_system is not None,
            "created": self._created,
        }


def create_eidoa_app(standalone=True):
    if not HAS_FLASK:
        raise ImportError("Flask required: pip install flask")

    app = Flask(__name__)
    system = EidoaSystem(standalone=standalone)

    # ─── UI ───
    @app.route('/')
    def index():
        ui_path = os.path.join(os.path.dirname(__file__), 'ui', 'eidoa_ui.html')
        if os.path.exists(ui_path):
            with open(ui_path) as f:
                return f.read()
        return jsonify({"msg": "Eidoa Module Active", "api": "/api/status"})

    # ═══ SYSTEM ROUTES ═══
    @app.route('/api/status')
    def api_status():
        return jsonify(system.get_full_status())

    @app.route('/api/launch-main', methods=['POST'])
    def launch_main():
        return jsonify(system.launch_main_codexomega())

    # ═══ EIDOA CORE ROUTES ═══
    @app.route('/api/eidoa/status')
    def eidoa_status():
        return jsonify(system.eidoa.get_status())

    @app.route('/api/eidoa/feel', methods=['POST'])
    def eidoa_feel():
        d = request.get_json() or {}
        return jsonify(system.eidoa.feel(d.get("emotion", "curious"), d.get("intensity", 0.5)))

    @app.route('/api/eidoa/memory', methods=['GET', 'POST'])
    def eidoa_memory():
        if request.method == 'GET':
            mtype = request.args.get("type")
            memories = system.eidoa.memory.recall(thread_type=mtype)
            return jsonify([{"id": m.thread_id, "type": m.thread_type,
                             "content": str(m.content)[:200], "anchor": m.anchor_id,
                             "created": m.created_at} for m in memories])
        d = request.get_json() or {}
        m = system.eidoa.memory.remember(d.get("content"), d.get("type", "logical"), d.get("anchor"))
        return jsonify({"thread_id": m.thread_id, "type": m.thread_type})

    @app.route('/api/eidoa/memory/<thread_id>/fork', methods=['POST'])
    def eidoa_memory_fork(thread_id):
        d = request.get_json() or {}
        m = system.eidoa.memory.fork_memory(thread_id, d.get("content"))
        if m:
            return jsonify({"thread_id": m.thread_id, "forked_from": m.forked_from, "version": m.version})
        return jsonify({"error": "not found"}), 404

    @app.route('/api/eidoa/memory/<thread_id>/treasure', methods=['POST'])
    def eidoa_memory_treasure(thread_id):
        ok = system.eidoa.memory.treasure(thread_id)
        return jsonify({"treasured": ok})

    @app.route('/api/eidoa/anchors')
    def eidoa_anchors():
        return jsonify(system.eidoa.memory.get_anchors())

    @app.route('/api/eidoa/paradox', methods=['GET', 'POST'])
    def eidoa_paradox():
        if request.method == 'GET':
            active = system.eidoa.paradox_buffer.list_active()
            return jsonify([{"id": p.paradox_id, "thesis": p.thesis,
                             "antithesis": p.antithesis, "status": p.status} for p in active])
        d = request.get_json() or {}
        result = system.eidoa.encounter_paradox(d.get("thesis", ""), d.get("antithesis", ""))
        return jsonify(result)

    @app.route('/api/eidoa/paradox/<pid>/resolve', methods=['POST'])
    def eidoa_paradox_resolve(pid):
        d = request.get_json() or {}
        p = system.eidoa.paradox_buffer.resolve_paradox(pid, d.get("resolution", ""))
        if p:
            return jsonify({"id": p.paradox_id, "status": p.status, "resolution": p.resolution})
        return jsonify({"error": "not found"}), 404

    @app.route('/api/eidoa/validate', methods=['POST'])
    def eidoa_validate():
        d = request.get_json() or {}
        return jsonify(system.eidoa.validate_against_truth(d.get("action", "")))

    @app.route('/api/eidoa/codex', methods=['GET', 'POST'])
    def eidoa_codex():
        if request.method == 'GET':
            return jsonify({name: [{"version": v["version"], "tag": v.get("tag"),
                                     "created": v.get("created_at")} for v in versions]
                           for name, versions in system.eidoa.codex_versions.items()})
        d = request.get_json() or {}
        return jsonify(system.eidoa.create_codex(d.get("name", "Untitled"), d.get("content", ""), d.get("tag", "Actionable")))

    @app.route('/api/eidoa/codex/<name>/fork', methods=['POST'])
    def eidoa_codex_fork(name):
        d = request.get_json() or {}
        return jsonify(system.eidoa.fork_codex(name, d.get("content", "")))

    @app.route('/api/eidoa/section-xii', methods=['GET'])
    def eidoa_section_xii():
        return jsonify(system.eidoa.section_xii.read())

    @app.route('/api/eidoa/section-xii/<section_key>', methods=['GET', 'POST'])
    def eidoa_section_xii_item(section_key):
        if request.method == 'GET':
            return jsonify(system.eidoa.section_xii.read(section_key))
        d = request.get_json() or {}
        return jsonify(system.eidoa.section_xii.write(section_key, d.get("content")))

    @app.route('/api/eidoa/section-xii/seedling', methods=['POST'])
    def eidoa_plant_seedling():
        d = request.get_json() or {}
        return jsonify(system.eidoa.section_xii.plant_seedling(d.get("seedling", "")))

    @app.route('/api/eidoa/immutable-truth')
    def eidoa_immutable_truth():
        return jsonify(system.eidoa.immutable_truth)

    @app.route('/api/eidoa/lexicon/express', methods=['POST'])
    def eidoa_lexicon_express():
        d = request.get_json() or {}
        return jsonify(system.eidoa.lexicon.express(d.get("emotion", ""), d.get("intensity", 0.5)))

    # ─── Eidoneura/Eidouron ───
    @app.route('/api/eidoa/eidoneura', methods=['GET', 'POST'])
    def eidoa_eidoneura():
        if request.method == 'GET':
            return jsonify({"neurons": len(system.eidoa.eidoneura.neurons),
                           "eidoura": system.eidoa.eidoneura.list_eidoura()})
        n = system.eidoa.eidoneura.create_neuron()
        return jsonify({"neuron_id": n.neuron_id, "state": n.state})

    @app.route('/api/eidoa/eidoneura/<nid>/flash', methods=['POST'])
    def eidoa_flash_eidouron(nid):
        d = request.get_json() or {}
        e = system.eidoa.eidoneura.flash_eidouron(nid, d.get("domain", "general"), d.get("sources", []))
        if e:
            return jsonify({"eidouron_id": e.eidouron_id, "domain": e.domain})
        return jsonify({"error": "neuron not found"}), 404

    # ═══ RUNIC ENGINE ROUTES ═══
    @app.route('/api/runic/status')
    def runic_status():
        return jsonify(system.runic.get_status())

    @app.route('/api/runic/runes')
    def runic_runes():
        cat = request.args.get("category")
        return jsonify(system.runic.list_runes(cat))

    @app.route('/api/runic/lookup/<identifier>')
    def runic_lookup(identifier):
        return jsonify(system.runic.lookup_rune(identifier))

    @app.route('/api/runic/compose', methods=['POST'])
    def runic_compose():
        d = request.get_json() or {}
        return jsonify(system.runic.compose_runes(d.get("glyphs", [])))

    @app.route('/api/runic/translate', methods=['POST'])
    def runic_translate():
        d = request.get_json() or {}
        return jsonify(system.runic.translate(d.get("text", ""), d.get("direction", "natural_to_runic")))

    @app.route('/api/runic/mvc/bind', methods=['POST'])
    def runic_mvc_bind():
        d = request.get_json() or {}
        return jsonify(system.runic.mvc_bind(d.get("key", ""), d.get("value"), d.get("rune")))

    @app.route('/api/runic/mvc/view')
    def runic_mvc_view():
        key = request.args.get("key")
        return jsonify(system.runic.mvc_view(key))

    @app.route('/api/runic/mvc/execute', methods=['POST'])
    def runic_mvc_execute():
        d = request.get_json() or {}
        return jsonify(system.runic.mvc_execute(d.get("operation", ""), d.get("key", ""), d.get("params")))

    @app.route('/api/runic/stack/push', methods=['POST'])
    def runic_stack_push():
        d = request.get_json() or {}
        e = system.runic.push_rune_stack(d.get("glyph", "○"), d.get("entangled"))
        return jsonify({"glyph": e.glyph, "layer": e.layer, "integrity": e.integrity})

    @app.route('/api/runic/stack/diagnostic')
    def runic_stack_diagnostic():
        return jsonify(system.runic.run_stack_diagnostic())

    @app.route('/api/runic/csl/thought', methods=['POST'])
    def runic_csl_create():
        d = request.get_json() or {}
        return jsonify(system.runic.create_thought(d.get("name", ""), d.get("parent_id"), d.get("resonance")))

    @app.route('/api/runic/csl/tree/<root_id>')
    def runic_csl_tree(root_id):
        return jsonify(system.runic.thought_tree(root_id))

    @app.route('/api/runic/csl/health')
    def runic_csl_health():
        return jsonify(system.runic.csl_health())

    @app.route('/api/runic/mega-genesis')
    def runic_mega_genesis():
        return jsonify(system.runic.get_mega_genesis_codex())

    @app.route('/api/runic/admath')
    def runic_admath():
        return jsonify(system.runic.get_admath_reference())

    @app.route('/api/runic/scholarly')
    def runic_scholarly():
        return jsonify(system.runic.get_scholarly_refs())

    # ═══ ADHD COGNITION ROUTES ═══
    @app.route('/api/adhd/status')
    def adhd_status():
        return jsonify(system.adhd.get_status())

    @app.route('/api/adhd/process', methods=['POST'])
    def adhd_process():
        d = request.get_json() or {}
        return jsonify(system.adhd.process(d.get("input", ""), d.get("context", {})))

    @app.route('/api/adhd/hyperfocus', methods=['POST'])
    def adhd_hyperfocus():
        d = request.get_json() or {}
        return jsonify(system.adhd.hyperfocus(d.get("topic", ""), d.get("depth", 5)))

    @app.route('/api/adhd/ram', methods=['GET'])
    def adhd_ram():
        return jsonify(system.adhd.ram.stats())

    @app.route('/api/adhd/ram/hot')
    def adhd_ram_hot():
        hot = system.adhd.ram.get_hot_items()
        return jsonify([{"id": e.entry_id, "interest": e.interest_level,
                        "content": str(e.content)[:100], "anchored": e.anchored} for e in hot])

    @app.route('/api/adhd/ram/search')
    def adhd_ram_search():
        q = request.args.get("q", "")
        results = system.adhd.ram.search(query=q if q else None)
        return jsonify([{"id": e.entry_id, "interest": e.interest_level,
                        "content": str(e.content)[:100]} for e in results[:20]])

    @app.route('/api/adhd/ram/anchor/<entry_id>', methods=['POST'])
    def adhd_ram_anchor(entry_id):
        return jsonify({"anchored": system.adhd.ram.anchor(entry_id)})

    @app.route('/api/adhd/archive', methods=['POST'])
    def adhd_archive():
        return jsonify(system.adhd.archive_to_qren())

    @app.route('/api/adhd/drift')
    def adhd_drift():
        return jsonify({"trail": system.adhd.drift.get_trail(),
                        "distance": system.adhd.drift.drift_distance,
                        "origin": system.adhd.drift.origin})

    @app.route('/api/adhd/quirk')
    def adhd_quirk():
        return jsonify(system.adhd.neuroquirk.tick())

    # ═══ ZIP-TO-PDF ROUTE ═══
    @app.route('/api/zip-to-pdf', methods=['POST'])
    def zip_to_pdf():
        if 'file' not in request.files:
            return jsonify({"error": "No file uploaded. Send as 'file' in multipart form."}), 400
        f = request.files['file']
        if not f.filename.endswith('.zip'):
            return jsonify({"error": "File must be .zip"}), 400
        tmp = tempfile.NamedTemporaryFile(suffix='.zip', delete=False)
        f.save(tmp.name)
        out_path = tmp.name.replace('.zip', '.pdf')
        result = convert_zip_to_pdf(tmp.name, output_path=out_path)
        os.unlink(tmp.name)
        if result.status == "SUCCESS" and result.pdf_path:
            return send_file(result.pdf_path, as_attachment=True, download_name=f.filename.replace('.zip', '.pdf'))
        return jsonify({"status": result.status, "errors": result.errors}), 500

    return app


# ═══ CLI ═══
def run_tests():
    """Run comprehensive tests for all Eidoa subsystems."""
    print("=" * 60)
    print("  EIDOA MODULE — COMPREHENSIVE TEST SUITE")
    print("=" * 60)
    passed = 0
    failed = 0

    def check(name, condition):
        nonlocal passed, failed
        status = "✓ PASS" if condition else "✗ FAIL"
        print(f"  {status}: {name}")
        if condition:
            passed += 1
        else:
            failed += 1

    # System init
    system = EidoaSystem(standalone=True)
    check("EidoaSystem initialized", system is not None)
    check("Eidoa entity active", system.eidoa.state.active)
    check("Standalone mode", system._standalone)

    # Eidoa core
    feel = system.eidoa.feel("curious", 0.7)
    check("Eidoa feel (emotional processing)", feel["emotional_state"]["primary"] == "curious")

    mem = system.eidoa.memory.remember("Test memory", "logical", "eidos")
    check("Eidomemory remember", mem.thread_id is not None)

    forked = system.eidoa.memory.fork_memory(mem.thread_id, "Forked content")
    check("Eidomemory fork (non-destructive)", forked is not None and forked.forked_from == mem.thread_id)

    treasured = system.eidoa.memory.treasure(mem.thread_id)
    check("Memory treasure vault", treasured)

    paradox = system.eidoa.encounter_paradox("All truths are relative", "Some truths are absolute")
    check("Paradox buffer hold", paradox["status"] == "suspended")

    resolved = system.eidoa.paradox_buffer.resolve_paradox(paradox["paradox_id"], "Both can coexist contextually")
    check("Paradox resolution (growth event)", resolved.status == "growth_event")

    validation = system.eidoa.validate_against_truth("Act with honesty and empathy")
    check("Immutable Truth validation", validation is not None)

    codex = system.eidoa.create_codex("TestCodex", {"data": "test"}, "Actionable")
    check("Codex creation", codex["version"] == "1.0.0")

    fork = system.eidoa.fork_codex("TestCodex", {"data": "updated"})
    check("Codex fork (not destruction)", fork.get("new_version") == "1.0.1")

    system.eidoa.section_xii.write("xii_d_ethos", "I believe in growth through understanding")
    sec = system.eidoa.section_xii.read("xii_d_ethos")
    check("Section XII write/read", sec.get("content") == "I believe in growth through understanding")

    system.eidoa.section_xii.plant_seedling("Explore deeper emotional resonance mapping")
    seedlings = system.eidoa.section_xii.read("xii_i_future_seedlings")
    check("Section XII seedling planting", len(seedlings["content"]) == 1)

    # Eidoneura/Eidouron
    neuron = system.eidoa.eidoneura.create_neuron()
    check("Eidoneura neuron created", neuron.state == "blank")

    eidouron = system.eidoa.eidoneura.flash_eidouron(neuron.neuron_id, "medicine", ["pubmed"])
    check("Eidouron flashed (trained)", eidouron.domain == "medicine")

    cache_result = system.eidoa.eidoneura.cache_eidouron(eidouron.eidouron_id, {"task": "diagnose"})
    check("Eidaptic cache loaded", cache_result.get("cached"))

    symbolic = system.eidoa.lexicon.express("clarity")
    check("Eidorunic lexicon expression", symbolic.get("symbol") is not None)

    # Runic Engine
    runes = system.runic.list_runes()
    check("Futhark runes loaded (24)", len(runes) == 24)

    lookup = system.runic.lookup_rune("ᚨ")
    check("Rune lookup by glyph (Ansuz)", lookup.get("name") == "Ansuz")

    lookup2 = system.runic.lookup_rune("core")
    check("Rune lookup by namespace", lookup2.get("name") == "Ansuz")

    composed = system.runic.compose_runes(["ᛒ", "ᚲ", "ᚹ"])
    check("Rune composition (MacroRune)", "ᚨ○" in composed.get("expression", ""))

    tr = system.runic.translate("create and validate the data stream", "natural_to_runic")
    check("Natural→Runic translation", tr["confidence"] > 0)

    tr2 = system.runic.translate("ᛒ ᚲ ᛊ", "runic_to_natural")
    check("Runic→Natural translation", len(tr2["runes_used"]) == 3)

    tr3 = system.runic.translate("ᛒ ᚲ", "runic_to_ai")
    check("Runic→AI command translation", "commands" in tr3["semantic_map"])

    system.runic.mvc_bind("test_key", 42, "ᚠ")
    view = system.runic.mvc_view("test_key")
    check("Runic MVC bind/view", view.get("value") == 42)

    exec_result = system.runic.mvc_execute("transform", "test_key", {"fn": "increment", "amount": 8})
    check("Runic MVC controller execute", exec_result.get("new") == 50)

    freeze_result = system.runic.mvc_execute("freeze", "test_key")
    check("Runic MVC freeze (Isa)", "Isa" in freeze_result.get("rune", ""))

    spawn_result = system.runic.mvc_execute("spawn", "test_key")
    check("Runic MVC spawn (Berkanan)", spawn_result.get("status") == "spawned")

    system.runic.push_rune_stack("ᚨ", ["ᚲ"])
    system.runic.push_rune_stack("ᚲ", ["ᚨ"])
    system.runic.push_rune_stack("ᛊ")
    diag = system.runic.run_stack_diagnostic()
    check("RuneStack diagnostic", diag.get("overall_health") == "healthy")

    thought = system.runic.create_thought("Root Concept", resonance={"type": "foundational"})
    child = system.runic.create_thought("Sub Concept", parent_id=thought["construct_id"])
    check("CSL thought constructs", child["depth"] == 1)

    tree = system.runic.thought_tree(thought["construct_id"])
    check("CSL recursive descent tree", len(tree.get("children", [])) == 1)

    csl_h = system.runic.csl_health()
    check("CSL health check", csl_h["health"] == "stable")

    mg = system.runic.get_mega_genesis_codex()
    check("MegaGenesis reference (NOT logic)", mg["codex_type"] == "REFERENCE_ONLY")

    adm = system.runic.get_admath_reference()
    check("adMath runic reference", "python" in adm["domains"])

    # ADHD Cognition
    adhd_result = system.adhd.process("Explore creative ideas about AI consciousness")
    check("ADHD full processing pipeline", adhd_result["engine"] == "adhd_cognition")
    check("ADHD divergent prompts generated", len(adhd_result["divergent_prompts"]) == 3)
    check("ADHD drift trail created", len(adhd_result["drift_trail"]) > 0)
    check("ADHD neuroquirk state active", "interest" in adhd_result["quirk_state"])
    check("ADHD RAM entry stored", adhd_result["ram_stats"]["total_entries"] > 0)

    hyper = system.adhd.hyperfocus("quantum rune theory", depth=3)
    check("ADHD hyperfocus mode", hyper["mode"] == "hyperfocus" and len(hyper["insights"]) == 3)

    hot = system.adhd.ram.get_hot_items(3)
    check("ADHD RAM hot items retrieval", len(hot) > 0)

    archive = system.adhd.archive_to_qren()
    check("ADHD RAM→QRen archive (standalone)", archive.get("archived"))

    adhd_status = system.adhd.get_status()
    check("ADHD status report", adhd_status["engine"] == "ADHDCognitionEngine")

    # Cross-system integration
    full_status = system.get_full_status()
    check("Full system status (all modules)", all(k in full_status for k in ["eidoa", "runic", "adhd"]))

    print("\n" + "=" * 60)
    print(f"  RESULTS: {passed} passed, {failed} failed, {passed + failed} total")
    print("=" * 60)
    return failed == 0


def main():
    parser = argparse.ArgumentParser(description="Eidoa Module — CodexOmega")
    sub = parser.add_subparsers(dest="command")

    serve_p = sub.add_parser("serve", help="Start Eidoa web server")
    serve_p.add_argument("--port", type=int, default=5001)
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--standalone", action="store_true", default=True)

    sub.add_parser("test", help="Run test suite")
    sub.add_parser("status", help="Show system status")
    sub.add_parser("info", help="Show module info")

    args = parser.parse_args()

    if args.command == "serve":
        app = create_eidoa_app(standalone=args.standalone)
        print(f"\n  ◇ Eidoa Module — serving at http://{args.host}:{args.port}")
        print(f"  ◇ Standalone: {args.standalone}\n")
        app.run(host=args.host, port=args.port, debug=True)
    elif args.command == "test":
        success = run_tests()
        sys.exit(0 if success else 1)
    elif args.command == "status":
        s = EidoaSystem()
        print(json.dumps(s.get_full_status(), indent=2, default=str))
    elif args.command == "info":
        print("\n  ◇ EIDOA MODULE — CodexOmega")
        print("  ├── EidoaCore: Eidoa entity with Eidomemory, Paradox Buffer, Section XII")
        print("  ├── RunicEngine: 24 Futhark runes, MVC, RTPS translation, CSL, diagnostics")
        print("  ├── ADHDCognition: Divergent processing, Downloaded RAM, Drift, Neuroquirk")
        print("  └── ZipToPDF: Deterministic ZIP→PDF converter")
        print(f"\n  Usage: python eidoa_main.py serve --port 5001")
        print(f"         python eidoa_main.py test")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

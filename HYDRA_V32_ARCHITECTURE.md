# HYDRA V3.2 Architecture (`core/orchestrator.py`)

```text
USER REQUEST
   ↓
INTENT & TASK CLASSIFICATION (core/router_node.py + core/architecture_router.py)
   ↓
DYNAMIC SKILL DISCOVERY (core/skill_registry.py -> hydra_skills/*.yaml)
   ↓
PLANNING & TASK LEDGER (core/task_ledger.py: plan-gate, 7 statuses, failure-streak)
   ↓
SPECIALIZED AGENT & MODEL ROUTING (core/orchestrator.py: Qwen / DeepSeek, quality-first)
   ↓
TOOLS & ORACLES (SemanticCodeEngine, Context7, PlaywrightMCP, MathEngine, ResearchEngine)
   ↓
INDEPENDENT VERIFICATION & ERROR CORRECTION (core/verification_engine.py)
   ↓
FINAL ANSWER WITH EVIDENCE (TaskLedger + VerificationReport + Provenance)
```

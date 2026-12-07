"""Isolated repository dogfooding demonstration showing drift propagation and remediation."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from init_workspace import DOGFOOD_WORKSPACE_ID, initialize_dogfooding_workspace

from reval import RetrievalPolicy, Reval
from reval.sentinel import sync_workspace_sources


def run_dogfooding_demo() -> dict[str, object]:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        docs_dir = tmp_root / "repo_copy"
        db_path = tmp_root / "repo_context.rl"

        init_info = initialize_dogfooding_workspace(db_path=db_path, workspace_dir=docs_dir)
        print("1. Initialized isolated dogfooding workspace from canonical repo files:")
        print(f"   Health before drift: {json.dumps(init_info['health'])}")

        # Simulate changing a single section inside the isolated copy of AGENTS.md
        copied_agents = docs_dir / "AGENTS.md"
        original_text = copied_agents.read_text(encoding="utf-8")
        updated_text = original_text.replace(
            "persistent workspaces and `\":memory:\"` for isolated unit tests.",
            "persistent workspaces (now with WAL audit sidecars) and `\":memory:\"` for isolated unit tests.",
        )
        if updated_text == original_text:
            updated_text = original_text + "\n\n## Architecture & Engineering Guardrails\nRequire WAL audit sidecar on .rl writes.\n"
        copied_agents.write_text(updated_text, encoding="utf-8")

        with Reval.open(db_path, workspace_id=DOGFOOD_WORKSPACE_ID) as rv:
            sync_results = [r for r in sync_workspace_sources(rv, workspace_root=docs_dir) if r.changed]
            assert len(sync_results) == 1
            upd = sync_results[0]
            print("\n2. Modified isolated copy of AGENTS.md (Architecture & Engineering Guardrails section):")
            print(f"   Analysis mode:             {upd.analysis_mode}")
            print(f"   Directly stale claims:     {upd.directly_stale_claims}")
            print(f"   Cascaded stale claims:     {upd.cascaded_stale_claims}")
            print(f"   Preserved section claims:  {upd.unaffected_source_claims}")
            print(f"   Preserved references:      {upd.unaffected_reference_claims}")
            print(f"   Remediation req decisions: {upd.remediation_required_decisions}")

            strict_blocked = rv.retrieve("WorkspaceOwner", policy=RetrievalPolicy.STRICT)
            strict_refs = rv.retrieve("README", policy=RetrievalPolicy.STRICT)
            print("\n3. Strict retrieval behavior during drift:")
            print(f"   WorkspaceOwner items returned: {len(strict_blocked.items)}, blocked: {[b.claim_id for b in strict_blocked.blocked]}")
            print(f"   Unaffected README citation:    {[i.claim_id for i in strict_refs.items]}")

            print("\n4. Performing evidence-backed repair and explicit executed-decision remediation...")
            rep_storage = rv.repair(
                claim_id="repo_storage_mode",
                new_statement="Reval uses Relate in single-file (.rl) mode with WAL audit sidecars and :memory: for tests.",
                new_object_value="single_file_rl_wal_audit",
                source_id="agents-md",
                resolution_note="Reconciled against updated AGENTS.md guardrails",
                actor="dogfood-agent",
            )
            rep_cypher = rv.repair(
                claim_id="repo_cypher_binding",
                new_statement="All Relate Cypher statements must use $param bindings and never interpolate strings.",
                new_object_value="dollar_param_only",
                source_id="agents-md",
                resolution_note="Confirmed Cypher constraint still holds",
                actor="dogfood-agent",
            )
            rep_owner = rv.repair(
                claim_id="repo_single_owner",
                new_statement="WorkspaceOwner serializes .rl operations on one thread and coordinates WAL audit sidecar writes.",
                new_object_value="WorkspaceOwner_single_thread_wal",
                source_id="arch-overview",
                resolution_note="Updated ownership contract after AGENTS.md change",
                actor="dogfood-agent",
            )
            rep_mcp = rv.repair(
                claim_id="repo_mcp_bridge",
                new_statement="Reval MCP stdio server routes calls through updated WorkspaceOwner HTTP server.",
                new_object_value="stdio_and_http_bridge_v2",
                source_id="arch-overview",
                resolution_note="Confirmed MCP compatibility with updated WorkspaceOwner",
                actor="dogfood-agent",
            )
            exec_before_rem = rv.inspect("dec_arch_single_owner")["record"]["integrity_status"]
            rem = rv.remediate_decision(
                decision_id="dec_arch_single_owner",
                actor="platform-lead",
                remediation_note="Verified WorkspaceOwner handles WAL audit sidecars cleanly",
                action_taken="Completed regression audit on WorkspaceOwner locking",
            )
            after_repair = rv.retrieve("WorkspaceOwner", policy=RetrievalPolicy.STRICT)
            print(f"   Proposed decision status after repair: {rv.inspect('dec_mcp_assistant_adoption')['record']['integrity_status']}")
            print(f"   Executed decision before remediate:    {exec_before_rem}")
            print(f"   Executed decision after remediate:     {rem.integrity_status}")
            print(f"   Strict retrieval after repair:         {[i.claim_id for i in after_repair.items]}")

            return {
                "analysis_mode": upd.analysis_mode,
                "directly_stale": upd.directly_stale_claims,
                "cascaded_stale": upd.cascaded_stale_claims,
                "preserved_source": upd.unaffected_source_claims,
                "preserved_refs": upd.unaffected_reference_claims,
                "repaired_claims": [
                    rep_storage.new_claim_id,
                    rep_cypher.new_claim_id,
                    rep_owner.new_claim_id,
                    rep_mcp.new_claim_id,
                ],
                "remediated_decision": rem.decision_id,
                "strict_after_repair": [i.claim_id for i in after_repair.items],
            }


if __name__ == "__main__":
    run_dogfooding_demo()

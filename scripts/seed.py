from __future__ import annotations

from backend.agent.orchestrator import process_all_claims
from backend.output import write_all_outputs


def main() -> None:
    """Process all claims and write output artifacts."""
    process_all_claims()
    write_all_outputs()


if __name__ == "__main__":
    main()

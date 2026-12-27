# Release checklist

No release is created automatically. The 0.6.0 source is a baseline snapshot and the repository currently has no upstream history.

Before a future release:

1. Select and add a license with the repository owner's approval. HACS validation checks for a license; no license is selected in this repository yet.
2. Choose the supported Home Assistant and Python versions based on real integration tests. Record exact Home Assistant Core and llama.cpp versions used for verification.
3. Run offline tests, HACS validation, Hassfest, and the planned real Home Assistant tests. Resolve failures without silently ignoring checks.
4. Review the complete Git history and all files for API keys, personal information, real entity/room names, private infrastructure, and real request traces.
5. Update `manifest.json` and the changelog to the same release version. Keep integration source at `custom_components/assist_rewrite`.
6. Confirm the GitHub repository is public, Issues are enabled, repository description/topics are set, and the HACS custom-repository instructions are current.
7. Prepare release notes and inspect the exact diff. Release publication and push are separate owner actions.

This checklist does not authorize publication. Never force-push or publish automatically.

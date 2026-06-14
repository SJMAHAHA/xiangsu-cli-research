# Research Notes

## Reliable Findings

- A successful project-file write does not prove the editor or mobile preview
  accepted the behavioral change.
- Visual graphs require consistent edge records and reverse references on both
  endpoint ports.
- Display names and underlying variable identity may differ.
- Dry-run, automatic backups, structural validation, editor round trips, and
  device testing are separate verification stages.

## Lessons From The Unsuccessful Gameplay Prototype

An attempted three-shot football prototype did not reach reliable runtime
behavior. The useful outcome was a clearer verification model:

1. Validate source project structure.
2. Confirm the intended node and edge changes.
3. Reopen and save through the editor.
4. Verify visible behavior in editor preview.
5. Verify again on the target device.

The prototype itself and all related official or third-party assets are
intentionally excluded from this repository.

# Test fixtures

Policy, enforced by `tests/repo/test_fixtures_policy.py`:

- Only simulator-generated or sanitized data.
- No real map blobs.
- No app or plugin extracts.
- No account ids, device ids, tokens or other personal data.
- Only `.json`, `.yaml` and `.txt` files, each under 64 KiB.

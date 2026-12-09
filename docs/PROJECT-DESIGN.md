# Engineering design

## 功能模块

| ID | Module | Responsibility | Source | Tests |
| --- | --- | --- | --- | --- |
| M1 | Affine measurement | Canonical exact signed contributions, endpoints and half-width bound | `thermallink/affine` | `tests/test_affine.py` |
| M2 | Calibration fixture | Actual physical calibration identity and valid measurement capture | `thermallink/fixture` | `tests/test_fixture.py` |
| M3 | Reports | Preview, supported pairs and provenance verification | `thermallink/reports` | `tests/test_reports.py` |
| M4 | Vault | Atomic archive transitions and stable recovered records | `thermallink/vault` | `tests/test_vault.py` |

## 边界用例

| Case | Boundary | Runtime | Tests |
| --- | --- | --- | --- |
| TRAP-24 | Exact fraction on tolerance edge and opposite signs | `thermallink/affine/service.py` | `tests/test_affine.py` |
| TRAP-57 | Atomic rejection and persistent page boundaries | `thermallink/vault/service.py` | `tests/test_vault.py` |
| TRAP-58 | Same display label over distinct physical calibrations | `thermallink/fixture/service.py` | `tests/test_fixture.py` |
| TRAP-60 | Archived scalar uncertainty, signed derived forms and exact reuse | `thermallink/reports/service.py` | `tests/test_reports.py` |

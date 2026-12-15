# 4. Kiem thu va danh gia

## 4.1 Ket qua regression

```text
114 passed, 1 warning
git diff --check: passed
```

Warning hien tai la deprecation warning tu Starlette/AnyIO, khong phai test
failure. Test dung database tam va khong sua database production.

## 4.2 Detector runtime

| Rule | Dieu kien | Persistence |
|---|---|---:|
| `AC_WASTE` | AC bat va occupancy bang 0 | 10 phut |
| `LIGHT_WASTE` | Den bat va occupancy bang 0 | 10 phut |
| `AFTER_HOURS` | Ngoai lich, phong trong, thoi gian 18:00-06:00 | 40 phut |
| `POWER_SPIKE` | Power > median + `6 * max(1.4826*MAD, 0.05)` | 5 phut |

## 4.3 KPI ban giao duy nhat

SCEMS chi dung **Operational incident** lam KPI canh bao chinh. Cac rule chong
lan cung mot su co duoc gop lai thanh mot alert duy nhat; nhan rule van duoc
giu trong mo ta de truy vet.

Ket qua locked test:

| Metric | Ket qua |
|---|---:|
| Precision | 81.63% |
| Recall | 100% |
| F1 | 89.89% |
| False alarms/room/week | 0.30 |

Type-level counts chi dung de debug rule va khong phai KPI nghiem thu thu hai.

## 4.4 Alert va automation

- Alert lifecycle: `OPEN -> ACKNOWLEDGED -> RESOLVED`.
- Overlap AC/LIGHT/AFTER_HOURS duoc coalesce truoc khi insert.
- Dong bo detector idempotent.
- Weekly report cung mot week/building scope khong tao ban ghi trung.
- Ollama fallback khong lam mat backend facts va phai tra limitations.

## 4.5 Lenh lap lai

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate_detection.py --split validation
.\.venv\Scripts\python.exe scripts/evaluate_detection.py --split test
```

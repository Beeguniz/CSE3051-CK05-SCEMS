# 6. Governance, ROI va truy vet

## 6.1 Khai bao AI

SCEMS dung Ollama local nhu lop ho tro tom tat, giai thich alert va tra loi
cau hoi ve metrics. AI khong thay the nguoi van hanh, khong tu dong dieu khien
thiet bi va moi ket luan phai doi chieu backend.

## 6.2 Privacy va retention

Dataset hien tai chi co occupancy theo phong, khong co ten, MSSV, hinh anh hay
danh tinh. Neu dua du lieu that vao he thong, phai xac dinh chu so huu, muc
dich, quyen truy cap, thoi han luu tru, quy trinh su co va danh gia fairness.

## 6.3 ROI

ROI chi la mo hinh kich ban tren du lieu mo phong. Bao cao can tach:

- Loi ich nang luong gia dinh.
- Chi phi false positive/false negative.
- Chi phi trien khai va bao tri.
- Dieu kien dung hoac khong mo rong.

Gia dien, chi phi van hanh va muc tiet kiem that phai duoc xac minh truoc khi
ra quyet dinh dau tu.

## 6.4 Truy vet yeu cau

| Nhom | Bang chung hien tai |
|---|---|
| F1 | Dataset, schema, building/energy/occupancy queries |
| F2 | Waste rules, baseline, operational evaluator |
| F3 | Alert lifecycle, PATCH API, sync idempotency |
| F4 | Dashboard, filters, weekly report, AI summary |
| F5 | Metric contract, evaluator, ROI model |
| M1 | Ollama, structured output, readiness, fallback |
| M2 | FastAPI, SQLite, OpenAPI, frontend |
| M3 | SRS, tests, CI |
| M4 | GitHub PR, Actions, protected main |
| M5 | Data Card, dictionary, mapping, quality report |
| M6 | AI declaration, privacy, governance, ROI |
| M7 | Retrieval corpus, `app/rag.py`, tests |
| M8 | Allowlist, confirmation gate, audit log |
| M9 | Detector evaluator, weekly automation, idempotency |
| M10 | Video, slides va demo evidence nop rieng |

## 6.5 Checklist nop bai

- GitHub main da merge va CI xanh.
- ZIP source sach, chay duoc tu checkout moi.
- 6 tai lieu PDF/Word tuong ung voi 6 file Markdown nay.
- Anh dashboard, Swagger, chatbot, fallback, role va alert.
- Video demo, slide va bo cau hoi bao ve.
- Khong dua `docs/quan_ly_nhom/` vao repository hoac source ZIP.

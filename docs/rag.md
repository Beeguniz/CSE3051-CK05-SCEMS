# M7 — Retrieval-Augmented Generation cho SCEMS

## Phạm vi

M7 cung cấp truy xuất tài liệu dự án trước khi sinh câu trả lời. Corpus gồm
specification, SRS, kiến trúc, metrics, data card, agent, automation,
governance, ROI và hướng dẫn sử dụng.

## Luồng xử lý

```text
Câu hỏi → lexical retrieval → top-k chunks + nguồn [S1..Sn]
       → ngưỡng liên quan → Ollama tùy chọn → kiểm tra citation
       → câu trả lời grounded hoặc extractive fallback
```

Không cần Ollama để chạy retrieval hoặc CI. Bật `SCEMS_RAG_USE_OLLAMA=1` chỉ
khi muốn model diễn đạt lại context; output không có citation sẽ bị thay bằng
fallback trích xuất.

## API và đánh giá

M7 hiện cung cấp module `app/rag.py`, test `tests/test_rag.py` và script:

```powershell
python scripts/evaluate_rag.py
```

Các tiêu chí gồm Recall@3 trên câu hỏi trong phạm vi và tỷ lệ từ chối câu hỏi
ngoài phạm vi. RAG không được dùng ground truth vận hành để chọn ngưỡng.

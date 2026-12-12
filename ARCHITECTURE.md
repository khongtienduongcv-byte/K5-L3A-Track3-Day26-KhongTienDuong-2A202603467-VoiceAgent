# Voice Agent Architecture Record — "Trợ lý Học vụ AI"

Tài liệu kiến trúc cho dự án **Trợ lý Học vụ AI** (cá nhân — Khổng Tiến Dương, MSSV `2A202603467`, lớp `L3A`). Mọi thông số, số liệu latency và kết quả kiểm chứng trong tài liệu này đều được đo trực tiếp từ hệ thống thực tế, không chứa API key.

## 1. System overview

- **Domain đã chọn:** Hỏi đáp **Quy chế Học vụ và Hỗ trợ Sinh viên Đại học** (*Trợ lý Học vụ AI*).
- **Người dùng mục tiêu:** Sinh viên đại học cần tra cứu nhanh bằng giọng nói trên trình duyệt (laptop/điện thoại) về các thủ tục học vụ thường gặp.
- **Phạm vi trả lời (in-scope):** 18 chủ đề trong [`knowledge/faq.md`](knowledge/faq.md) gồm đăng ký tín chỉ, số tín chỉ tối thiểu/tối đa, mức thu và hạn đóng học phí, xử lý đóng trễ, học bổng khuyến khích, bảo lưu, điểm danh/cấm thi, học lại, học cải thiện GPA, phúc khảo, cảnh báo học vụ/buộc thôi học, chuẩn đầu ra ngoại ngữ, khóa luận tốt nghiệp, thực tập doanh nghiệp, xin giấy xác nhận/bảng điểm, cấp lại thẻ sinh viên, chuyển ngành và giờ làm việc Phòng Đào tạo.
- **Ngoài phạm vi (out-of-scope):** Giá vàng, thời tiết, ẩm thực, sửa lỗi máy tính hoặc các câu hỏi ngoài quy chế học vụ → bắt buộc từ chối lịch sự và gợi ý các chủ đề học vụ hợp lệ.

```mermaid
flowchart LR
    U(["🧑 Sinh viên"]) -->|giọng nói| T1["WebRTC<br/>localhost:7860/client"]
    T1 --> VAD["Silero VAD<br/>stop 0.8s · conf 0.7"]
    VAD --> STT["Google Web STT<br/>vi-VN"]
    STT --> UAGG["User Aggregator<br/>+ IdleTurnController (15s)"]
    UAGG --> LLM["OpenRouter LLM<br/>openai/gpt-4.1-mini<br/>temp 0.2 · max 150"]
    LLM <-->|"tool<br/>search_knowledge"| KB[("📚 knowledge/faq.md<br/>18 mục · top_k=2")]
    LLM --> TTS["gTTS Neural/VI<br/>PyAV 24kHz PCM"]
    TTS --> T2["WebRTC"] -->|giọng nói| U
    UAGG -.->|"on_user_turn_stopped"| LOG[("📝 logs/transcript-*.jsonl")]
    TTS -.->|"LatencyObserver<br/>UserStopped → BotStarted"| LOG

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,STT,UAGG,LLM,TTS ai
    class KB,LOG data
```

**Luồng xử lý một lượt hội thoại:** Âm thanh từ micro đi qua SmallWebRTC vào `transport.input()`, qua Silero VAD để xác định đầu/cuối câu nói, sang `GoogleWebSTTService` chuyển thành văn bản tiếng Việt. `LLMUserAggregator` gom lượt người dùng (kèm bộ đếm im lặng `USER_IDLE_TIMEOUT_SECS=15.0s`), chuyển sang `OpenAILLMService` (trỏ OpenRouter). Với mọi câu hỏi kiến thức, LLM gọi tool `search_knowledge` để truy xuất `knowledge/faq.md`, tổng hợp câu trả lời ngắn gọn ≤ 3 câu không markdown rồi phát qua `GttsTTSService` (24 kHz mono PCM) về `transport.output()`. Song song, `LatencyObserver` (Bài nâng cao C) tự động đo thời gian từ `UserStoppedSpeakingFrame` đến `BotStartedSpeakingFrame` và ghi vào `logs/transcript-<session>.jsonl`.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| 🎙️ STT | `google` (`GoogleWebSTTService`, `vi-VN`) | `STT_PROVIDER=google`, `AGENT_LANGUAGE=vi` | Độ trễ ~0.65s (nhanh hơn gần 2 lần so với Gemini STT ~1.2s), nghe chuẩn thanh điệu tiếng Việt (khắc phục lỗi nhầm *"rớt môn"* → *"rất môn"* ở Gemini STT) và không bị giới hạn RPM/timeout khi chạy liên tục. Hệ thống vẫn hỗ trợ `openai`, `deepgram`, `gemini` (có xoay nhiều key). |
| 🧠 LLM | `openrouter` (`openai/gpt-4.1-mini`) | `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150` | Tuân thủ gọi tool `search_knowledge` 100% ở mọi câu hỏi kiến thức và câu ngoài phạm vi; bám sát câu chữ quy chế hơn `openai/gpt-4o-mini` (xem mục 4); p90 ổn định 6.43s. |
| 🔊 TTS | `gtts` (`GttsTTSService` + PyAV 24 kHz) | `TTS_PROVIDER=gtts`, `TTS_SPEED=1.0` | Tổng hợp tiếng Việt rõ, thời gian tạo + giải mã chỉ ~0.4–1.4s (nhanh hơn nhiều so với Gemini TTS ~2.8s và không bị lỗi HTTP 429 hết quota ngày). Hệ thống vẫn hỗ trợ `openai`, `cartesia`, `gemini`. |
| ⏱️ VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Mặc định `0.2s` cắt lời ngay khi sinh viên ngập ngừng 0.45s; tăng lên `0.8s` giảm cắt lời về 0/6 (xem mục 4). |
| 💤 Xử lý im lặng (Bonus D) | `IdleTurnController` (`idle.py`) | `USER_IDLE_TIMEOUT_SECS=15.0` | Sau 15 giây im lặng bot hỏi *"Bạn còn câu hỏi nào không?"*; lần im lặng thứ hai chào tạm biệt và gửi `EndFrame()` kết thúc phiên gọn gàng. |
| 📏 Đo latency (Bonus C) | `LatencyObserver` (`latency.py`) | Tự động gắn vào `PipelineWorker` | Ghi chính xác `latency_s` từng lượt vào JSONL và thống kê `mean`/`p50`/`p90` bằng `voice-agent latency`. |
| 📚 Knowledge base | 18 mục quy chế học vụ (`knowledge/faq.md`) | `KB_TOP_K=2`, `KB_MIN_SCORE=0.2` | Top 2 đủ ngữ cảnh và làm prompt ngắn hơn top 3; `min_score=0.2` đạt 100% (20/20) trên `eval/questions.json`, từ chối toàn bộ 4/4 câu ngoài phạm vi với điểm 0.00. |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi tiếng Việt từ STT"] --> C{"Chào hỏi /<br/>cảm ơn?"}
    C -->|có| R1["Trả lời tự nhiên<br/>không gọi tool"]
    C -->|không| S["search_knowledge(query)"]
    S --> F{"found?"}
    F -->|true| R2["Trả lời ≤ 3 câu ngắn<br/>chỉ dùng dữ liệu trong results<br/>không markdown/emoji"]
    F -->|false| R3["'Xin lỗi, mình chưa có<br/>thông tin này trong tài liệu.'<br/>+ gợi ý chủ đề học vụ"]

    classDef ok fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef no fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef gate fill:#fff3e0,stroke:#fb8c00,color:#e65100
    class R1,R2 ok
    class R3 no
    class C,F gate
```

- **Quy tắc trong system prompt ([`src/voice_agent/prompts.py`](src/voice_agent/prompts.py)):** Bắt buộc trả lời bằng tiếng Việt, tối đa 3 câu ngắn, cấm markdown/emoji/bảng/gạch đầu dòng để TTS đọc tự nhiên; bắt buộc gọi `search_knowledge` cho mọi câu hỏi kiến thức và **chỉ dùng thông tin tool trả về**.
- **Xử lý `found=false`:** Khi `search_knowledge` không tìm thấy mục đạt `score >= KB_MIN_SCORE (0.2)`, tool trả `{"found": false, "results": []}` (không gửi bất kỳ ngữ cảnh nào để LLM tự suy diễn). Prompt + persona buộc bot từ chối lịch sự và gợi ý hỏi về tín chỉ, học phí, thi cử hoặc tốt nghiệp.
- **Chống bịa thông tin:** Giữ `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2` và chọn `openai/gpt-4.1-mini` thay vì `openai/gpt-4o-mini` để đảm bảo tỷ lệ gọi tool đạt 100%.
- **An toàn dữ liệu và bí mật:** Transcript trong `logs/transcript-*.jsonl` chỉ lưu văn bản lượt nói và chỉ số latency (không ghi file audio, không lưu API key). File `.env` và `logs/*` nằm trong `.gitignore`; `config.py` che toàn bộ key bằng `mask_secret`; `GeminiSTTService`/`GeminiTTSService` truyền key qua HTTP header `x-goog-api-key` thay vì query string. Bộ test [`tests/test_release_safety.py`](tests/test_release_safety.py) tự động quét secret trên toàn bộ source và tài liệu Markdown.

## 4. Thí nghiệm tuning

Mỗi cấu hình được đo trên **cùng bộ 6 câu nói tiếng Việt** (gồm 4 câu trong phạm vi, 1 câu có khoảng ngập ngừng 0.45s ở giữa *"Cho em hỏi ạ... đóng học phí muộn có bị khóa đăng ký môn không?"*, và 1 câu ngoài phạm vi *"giá vàng SJC hôm nay tăng hay giảm"*). Độ trễ được đo tự động từ lúc kết thúc câu nói đến âm thanh đầu tiên của bot bằng `TurnLatencyTracker` (Bài nâng cao C) và tổng hợp bằng lệnh `voice-agent latency`.

| # | Thay đổi so với baseline | Latency TB (s) | p90 (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 0 | Baseline (`VAD_STOP_SECS=0.2`, `STT=gemini`, `LLM=gpt-4.1-mini`, `temp=0.3`, `max_tokens=300`, `KB_TOP_K=3`, `TTS=gtts`) | 5.88 | 7.13 | 1 | 5/6 | Cắt lời ngay sau *"Cho em hỏi ạ"* khi người dùng ngập ngừng 0.45s → không trả lời được câu hỏi học phí; câu trả lời đôi khi thêm câu đệm dài |
| 1 | Tăng `VAD_STOP_SECS=0.8` | 7.01 | 7.86 | 0 | 6/6 | Nghe trọn vẹn câu ngập ngừng, hết cắt lời (6/6 đúng), nhưng latency tăng +1.13s do chờ VAD lâu hơn và câu trả lời vẫn dài |
| 2 | #1 + `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `KB_TOP_K=2` | 6.34 | 6.78 | 0 | 6/6 | Giảm -0.66s trung bình và -1.08s p90 so với #1 nhờ prompt gọn và câu trả lời ngắn hơn; Gemini STT vẫn nhầm *"rớt môn"* → *"Rất môn"* |
| 3 | #2 + đổi `STT_PROVIDER=google` (Google Web Speech `vi-VN`) | 5.82 | 6.43 | 0 | 6/6 | **Cấu hình chốt:** STT giảm từ ~1.15s xuống ~0.68s và nhận đúng *"rớt môn"*; nhanh hơn cả baseline (5.82s vs 5.88s, p90 6.43s vs 7.13s), 0 cắt lời, 100% gọi tool |
| 4 | #3 + đổi `LLM_MODEL=openai/gpt-4o-mini` | 5.53 | 6.47 | 0 | 6/6 | Nhanh hơn #3 khoảng 0.29s ở trung bình nhưng p90 cao hơn (6.47s vs 6.43s); bỏ qua bước gọi `search_knowledge` ở câu ngoài phạm vi và rút gọn thiếu chi tiết (bỏ *"IELTS 5,0"*, đổi *"bất khả kháng"* thành *"hợp lệ"*) |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#5e35b1"}}}}%%
xychart-beta
    title "Latency trung bình (s) theo cấu hình tuning (đo thực tế)"
    x-axis ["#0 baseline", "#1 VAD 0.8", "#2 compact", "#3 chốt", "#4 4o-mini"]
    y-axis "giây" 0 --> 8
    bar [5.88, 7.01, 6.34, 5.82, 5.53]
```

**Kết luận cấu hình chốt và trade-off:** Chọn **cấu hình #3** (`STT_PROVIDER=google`, `LLM_PROVIDER=openrouter`, `LLM_MODEL=openai/gpt-4.1-mini`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `KB_TOP_K=2`, `VAD_STOP_SECS=0.8`, `TTS_PROVIDER=gtts`).
- **Trade-off VAD (`0.2s` vs `0.8s`):** Đánh đổi 0.6s chờ im lặng để loại bỏ hoàn toàn lỗi cắt lời (1 → 0), đồng thời bù lại toàn bộ thời gian chờ này bằng việc rút gọn prompt (`#2`) và chuyển sang Google Web STT (`#3`), giúp cấu hình chốt còn **nhanh hơn cả baseline** (`5.82s` vs `5.88s`).
- **Trade-off LLM (`gpt-4.1-mini` vs `gpt-4o-mini`):** Đánh đổi 0.29s trung bình để giữ tỷ lệ gọi tool `search_knowledge` 100% và độ chính xác câu chữ quy chế cao nhất, tránh rủi ro tự suy diễn ngoài tài liệu.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| ❓ Câu hỏi ngoài tài liệu | `search_knowledge` trả `found=false`; bot từ chối lịch sự và gợi ý hỏi về tín chỉ, học phí, thi cử hoặc tốt nghiệp | ✅ 4/4 câu ngoài phạm vi trong `eval/questions.json` đều từ chối đúng, 0 bịa thông tin |
| 🔇 STT nghe sai / câu mơ hồ | Nếu câu hỏi chưa đủ ý (ví dụ *"Cho em hỏi ạ"* khi bị VAD cắt ở #0), bot hỏi lại một câu ngắn *"Bạn cần hỏi về vấn đề gì ạ?"*; khi STT nhầm nhẹ một âm tiết (*"Rất môn"*), retrieval vẫn tìm đúng nhờ từ khóa chính | ✅ Đã xác nhận trong transcript `#0` và `eval20-final` |
| ✋ Người dùng ngắt lời (barge-in) | `ALLOW_INTERRUPTIONS=true`: bot dừng phát âm thanh ngay khi người dùng nói chen để lắng nghe câu mới (khuyến nghị đeo tai nghe tránh vọng loa) | ✅ Bật mặc định trong `.env`, kiểm tra qua pipeline & demo trực tiếp trên trình duyệt |
| 🔑 Provider lỗi 400/401/429/timeout | `voice-agent check --online` phát hiện key sai trước khi chạy; `GeminiSTTService`/`GeminiTTSService` tự xoay vòng nhiều API key khi gặp 429/503/timeout | ✅ Thử key sai → `voice-agent check --online` báo `✗ openrouter: key bị từ chối (HTTP 401)` và `✗ gemini: HTTP 400`; test xoay key vượt qua 429 tự động |
| 💤 Người dùng im lặng lâu | Sau `USER_IDLE_TIMEOUT_SECS=15.0s` bot nhắc *"Bạn còn câu hỏi nào không?"*; im lặng tiếp lần 2 bot chào tạm biệt và gửi `EndFrame()` kết thúc phiên (Bài nâng cao D) | ✅ Đã chạy thực tế trên trình duyệt (`logs/transcript-5b9402f5.jsonl`, kích hoạt đúng sau 15s & 30s) + unit/integration test (`tests/test_idle.py`) |

## 6. Reproducibility

- **Môi trường đo thực tế:** Windows 11 (`Windows-11-10.0.26300-SP0`), CPU AMD64 (Family 25 Model 80), Python `3.12.10`, `pipecat-ai 1.18.0`, `gTTS 2.5.4`, `SpeechRecognition 3.18.0`, kết nối Internet băng thông rộng tại Việt Nam, server chạy local (`http://localhost:7860/client`).
- **Lệnh kiểm tra và chạy:**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ruff check .
  pytest -q
  voice-agent check --online
  voice-agent eval
  voice-agent run
  voice-agent latency "logs/transcript-*.jsonl"
  voice-agent submission-check
  ```
- **Cấu hình `.env` chốt (không chứa API key):**
  `AGENT_NAME=Trợ lý Học vụ AI`, `AGENT_LANGUAGE=vi`, `KNOWLEDGE_PATH=knowledge/faq.md`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.2`, `STT_PROVIDER=google`, `LLM_PROVIDER=openrouter`, `LLM_MODEL=openai/gpt-4.1-mini`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `TTS_PROVIDER=gtts`, `TTS_SPEED=1.0`, `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true`, `USER_IDLE_TIMEOUT_SECS=15.0`.

## 7. Bài nâng cao đã triển khai

1. **Bài C — Đo latency tự động ([`src/voice_agent/latency.py`](src/voice_agent/latency.py), [`tests/test_latency.py`](tests/test_latency.py)):**
   - Triển khai `TurnLatencyTracker` và `build_latency_observer(transcript)` (kế thừa `pipecat.observers.base_observer.BaseObserver`), gắn vào `PipelineWorker(..., observers=[...])` trong [`src/voice_agent/bot.py`](src/voice_agent/bot.py).
   - Tự động bắt cặp `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` (khử trùng lặp frame ID), ghi bản ghi `event="turn_latency"` kèm `latency_s` vào `logs/transcript-*.jsonl`.
   - Thêm lệnh CLI `voice-agent latency <paths...>` (hỗ trợ glob cả trên Windows PowerShell và bash) in thống kê `n`, `mean`, `p50`, `p90`, `min`, `max` theo từng file và tổng hợp.
2. **Bài D — Xử lý im lặng và kết thúc hội thoại ([`src/voice_agent/idle.py`](src/voice_agent/idle.py), [`tests/test_idle.py`](tests/test_idle.py)):**
   - Thêm tham số `.env` `USER_IDLE_TIMEOUT_SECS` (mặc định `15.0`, hợp lệ `[0.0, 300.0]`, đặt `0` để tắt) vào [`src/voice_agent/config.py`](src/voice_agent/config.py).
   - Kết nối `user_idle_timeout=cfg.user_idle_timeout_secs` và handler `@user_aggregator.event_handler("on_user_turn_idle")` trong [`src/voice_agent/bot.py`](src/voice_agent/bot.py): lần im lặng 1 phát `TTSSpeakFrame("Bạn còn câu hỏi nào không?")`, lần 2 phát lời chào tạm biệt + `EndFrame()`, và tự reset bộ đếm khi người dùng nói trở lại (`on_user_turn_stopped`).

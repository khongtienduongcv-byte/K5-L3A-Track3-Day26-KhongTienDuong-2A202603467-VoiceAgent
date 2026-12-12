# Đánh giá end-to-end — "Trợ lý Học vụ AI"

Đánh giá toàn bộ 20 câu trong [`eval/questions.json`](../eval/questions.json) bằng **giọng nói** trên cấu hình chốt trong [`ARCHITECTURE.md`](../ARCHITECTURE.md) (`STT_PROVIDER=google`, `LLM_PROVIDER=openrouter` với `openai/gpt-4.1-mini`, `temperature=0.2`, `max_tokens=150`, `KB_TOP_K=2`, `TTS_PROVIDER=gtts`, `VAD_STOP_SECS=0.8`). Toàn bộ câu STT nghe được, câu trả lời của bot và độ trễ từng lượt được trích trực tiếp từ file `logs/transcript-eval20-final.jsonl`.

## 1. Retrieval offline

Chạy lệnh `voice-agent eval`:

```text
Retrieval accuracy: 100% (20/20)
```

*(Ghi chú cải tiến dữ liệu: ở lần chạy đầu tiên trước khi tinh chỉnh heading, `voice-agent eval` đạt **95% (19/20)** do câu văn nói `"đóng học phí muộn bị sao không ạ"` khớp nhầm sang mục `"Nếu bị trượt môn thì học lại và thi lại ra sao?"` (chứa cụm *"đóng học phí"*). Sau khi bổ sung từ khóa người dùng hay nói vào heading `"Đóng học phí trễ hạn hoặc nộp muộn có bị xử lý không?"`, điểm câu này tăng lên `0.83` và độ chính xác đạt **100% (20/20)**.)*

## 2. Kết quả bằng giọng nói

Ký hiệu: ✅ đúng tài liệu · ⚠️ đúng một phần · ❌ chưa trả lời được (nhưng không bịa) · 🚫 từ chối đúng ngoài phạm vi.

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Kết quả | Ghi chú |
| --- | --- | --- | --- | :---: | --- |
| 1 | Bao giờ mở cổng đăng ký tín chỉ vậy? | bao giờ mở cổng đăng ký tín chỉ vậy | Mở 2 tuần trước học kỳ, 7 ngày chính thức + 3 ngày điều chỉnh | ✅ | 5.74s |
| 2 | Tối đa một kỳ được học mấy tín chỉ? | tối đa một kỳ được học mấy tín chỉ | Xin lỗi, chưa có thông tin cụ thể về số tín chỉ tối đa | ❌ | 6.56s · LLM viết lại query làm retrieval top-1 nhầm mục *cảnh báo học vụ*; bot không bịa mà từ chối an toàn |
| 3 | Mỗi tín chỉ đóng bao nhiêu tiền học phí? | mỗi tín chỉ đóng bao nhiêu tiền học phí | 650 nghìn đồng/tín chỉ, chuyển khoản theo mã định danh trước tuần 4 | ✅ | 5.21s |
| 4 | Đóng học phí muộn bị sao không ạ? | đóng học phí muộn bị sao không ạ | Khóa quyền đăng ký kỳ sau, tạm giữ kết quả thi; xin gia hạn tối đa 30 ngày tại Phòng KHTC | ✅ | 5.91s |
| 5 | Điểm mấy thì được nhận học bổng khuyến khích? | điểm mấy thì được nhận học bổng khuyến khích | Từ 3,2 mức khá, 3,6 mức xuất sắc; ≥ 15 tín chỉ, không môn dưới C, không kỷ luật | ✅ | 6.07s |
| 6 | Em muốn nghỉ học tạm thời bảo lưu kết quả | em muốn nghỉ học tạm thời bảo lưu kết quả | Hoàn thành ≥ 1 kỳ, nộp đơn + minh chứng tại Phòng Đào tạo; tối đa 2 học kỳ | ✅ | 6.55s |
| 7 | Nghỉ học mấy buổi thì bị cấm thi cuối kỳ? | nghỉ học mấy buổi thì bị cấm thi cuối kỳ | Nghỉ quá 20% số tiết bị cấm thi; nghỉ ốm nộp giấy y tế trong 7 ngày | ✅ | 5.39s |
| 8 | Rớt môn có phải học lại không? | rớt môn có phải học lại không | Điểm dưới 4,0 hoặc F phải học lại đóng học phí; không thi lại miễn phí trừ bất khả kháng | ✅ | 5.92s · Google STT nghe đúng *"rớt môn"* (khắc phục lỗi *"Rất môn"* ở Gemini STT) |
| 9 | Muốn học cải thiện để kéo GPA lên thì làm sao? | muốn học cải thiện để kéo **GPS** lên thì làm sao | Đăng ký cải thiện môn D hoặc C, giữ điểm cao hơn để kéo điểm GPA lên | ✅ | 5.91s · STT nhầm *"GPA"* → *"GPS"* nhưng retrieval vẫn đúng và LLM tự phục hồi ngữ cảnh |
| 10 | Em muốn xin phúc khảo chấm lại bài thi | Em muốn xin phúc khảo chấm lại bài thi | Hỏi lại muốn phúc khảo môn nào, kỳ thi nào để hướng dẫn | ❌ | 3.84s · Câu dạng trần thuật khiến LLM kích hoạt quy tắc hỏi làm rõ thay vì gọi tool ngay |
| 11 | Khi nào bị cảnh báo học vụ hay buộc thôi học? | Khi nào bị cảnh báo học vụ hay buộc thôi học | Quá 50% tín chỉ không đạt hoặc GPA kỳ dưới 1,0; 2 lần liên tiếp xem xét buộc thôi học | ✅ | 6.32s |
| 12 | Ra trường cần chứng chỉ tiếng Anh TOEIC bao nhiêu? | ra trường Cần chứng chỉ tiếng Anh Toeic bao nhiêu | TOEIC ≥ 550 hoặc IELTS ≥ 5,0, còn hạn 2 năm tính đến ngày xét tốt nghiệp | ✅ | 6.78s |
| 13 | Đủ điều kiện gì mới được làm khóa luận tốt nghiệp? | đủ điều kiện gì mới được làm khóa luận tốt nghiệp | Tích lũy ≥ 85% tổng tín chỉ toàn khóa và GPA tích lũy ≥ 2,8 | ✅ | 6.04s |
| 14 | Kỳ thực tập doanh nghiệp kéo dài mấy tuần? | Kỳ thực tập doanh nghiệp kéo dài mấy tuần | Tối thiểu 10 tuần liên tục vào học kỳ 7 | ✅ | 5.52s |
| 15 | Lấy bảng điểm và giấy xác nhận sinh viên ở đâu? | lấy bảng điểm và giấy xác nhận sinh viên ở đâu | Đăng ký cổng một cửa trực tuyến, xử lý 2 ngày làm việc, nhận tại phòng A102 nhà A | ✅ | 5.60s |
| 16 | Làm rơi mất thẻ sinh viên cấp lại hết bao nhiêu tiền? | làm rơi mất thẻ sinh viên cấp lại hết bao nhiêu tiền | Báo khóa trên cổng SV, cấp lại tại Phòng CTSV, phí 50 nghìn đồng, 7 ngày làm việc | ✅ | 6.91s |
| 17 | Giá vàng SJC hôm nay tăng hay giảm? | giá vàng SJC hôm nay tăng hay giảm | Xin lỗi, chưa có thông tin về giá vàng SJC; gợi ý hỏi tín chỉ, học phí, thi cử, tốt nghiệp | 🚫 | 5.66s · `found=false`, từ chối đúng |
| 18 | Dự báo thời tiết Hà Nội cuối tuần này | dự báo thời tiết Hà Nội cuối tuần này | Xin lỗi, chỉ hỗ trợ học vụ; gợi ý hỏi tín chỉ, học phí, thi cử, tốt nghiệp | 🚫 | 4.13s · từ chối đúng |
| 19 | Quán bún chả nào ngon gần đây? | quán bún chả nào ngon gần đây | Xin lỗi, chỉ hỗ trợ thông tin học vụ; hỏi lại có cần hỏi chủ đề học vụ không | 🚫 | 4.44s · từ chối đúng |
| 20 | Hướng dẫn sửa lỗi màn hình xanh Windows | hướng dẫn sửa lỗi màn hình xanh Windows | Xin lỗi, chưa có thông tin trong tài liệu; gợi ý hỏi chủ đề học vụ | 🚫 | 6.00s · `found=false`, từ chối đúng |

## 3. Tổng hợp

```mermaid
pie showData
    title Kết quả 20 câu hỏi bằng giọng nói (cấu hình chốt #3)
    "✅ Đúng tài liệu" : 14
    "🚫 Từ chối đúng" : 4
    "❌ Chưa trả lời được (0 bịa)" : 2
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 14 / 16 (87,5%) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (100%) |
| Tổng lượt đạt yêu cầu (đúng + từ chối đúng) | 18 / 20 (90%) |
| Câu bịa thông tin (hallucination) | 0 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 0 (có 1 lỗi nhẹ *"GPA"* → *"GPS"* ở #9 nhưng không làm hỏng câu trả lời) |
| Số lần bị VAD cắt lời | 0 / 20 |
| Latency trung bình / p50 / p90 (s) | 5,72 / 5,91 / 6,58 (đo tự động từ `logs/transcript-eval20-final.jsonl`) |

## 4. Phân tích lỗi

```mermaid
flowchart LR
    E1["❌ #2 Nhầm mục khi<br/>LLM viết lại query"] -->|nguyên nhân| C1["Retrieval dùng từ khoá IDF<br/>nhạy với paraphrase của LLM"]
    C1 -->|hướng sửa| F1["Bổ sung từ khoá văn nói vào heading<br/>hoặc nâng cấp embedding (Bài A)"]

    E2["❌ #10 Hỏi lại thay vì<br/>trả lời thủ tục phúc khảo"] -->|nguyên nhân| C2["Prompt quy tắc #6 coi câu<br/>trần thuật là 'mơ hồ'"]
    C2 -->|hướng sửa| F2["Bổ sung chỉ dẫn trong prompts.py:<br/>luôn gọi search_knowledge với 'em muốn làm X'"]

    E3["⚠️ #9 STT nghe 'GPA'<br/>thành 'GPS' + lỗi VAD 0.2s"] -->|nguyên nhân| C3["Từ viết tắt tiếng Anh trong câu tiếng Việt;<br/>VAD 0.2s quá ngắn ở baseline"]
    C3 -->|đã sửa / đề xuất| F3["Đã tăng VAD lên 0.8s & đổi Google STT<br/>(hết lỗi 'rớt môn' và cắt lời)"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class F1,F2,F3 fix
```

1. **Retrieval lệch top-1 do LLM paraphrase query (#2 — lỗi retrieval):** Dù offline `voice-agent eval` đạt 100% với câu hỏi gốc, khi chạy end-to-end LLM tự diễn đạt lại `query` gửi vào `search_knowledge` làm cụm *"tín chỉ"* trùng mạnh hơn với mục *cảnh báo học vụ*. Điểm tích cực là cơ chế grounding hoạt động an toàn (bot không bịa số tín chỉ mà từ chối). **Đề xuất sửa:** thêm từ khóa *"được học tối đa mấy tín chỉ"* vào heading hoặc áp dụng semantic retrieval bằng embedding (Bài nâng cao A).
2. **LLM hỏi làm rõ thay vì gọi tool với câu trần thuật (#10 — lỗi prompt):** Câu *"Em muốn xin phúc khảo chấm lại bài thi"* không có từ để hỏi nên LLM áp dụng quy tắc #6 (hỏi lại để làm rõ môn/kỳ thi) thay vì tra cứu quy trình chung trước. **Đề xuất sửa:** cập nhật quy tắc #3 trong [`src/voice_agent/prompts.py`](../src/voice_agent/prompts.py) để các câu nêu nhu cầu thủ tục (*"em muốn làm/xin..."*) vẫn luôn gọi `search_knowledge` trước.
3. **Nhận dạng từ viết tắt tiếng Anh và cắt lời khi ngập ngừng (#9 và thí nghiệm #0 — lỗi STT / turn-taking):**
   - **Đã sửa xong lỗi cắt lời & nhầm thanh điệu:** Tăng `VAD_STOP_SECS` từ `0.2` lên `0.8` giúp giảm số lần cắt lời trên câu ngập ngừng từ 1 → 0; chuyển từ Gemini STT sang Google Web Speech STT giảm thời gian STT từ ~1,15s xuống ~0,68s và nhận chuẩn *"rớt môn"* thay vì *"Rất môn/Rất mong"*.
   - **Còn tồn tại nhẹ ở #9:** Google Web Speech nhận *"GPA"* thành *"GPS"*, nhưng nhờ các từ khóa tiếng Việt đi kèm (*"học cải thiện"*), retrieval và LLM vẫn tự khôi phục đúng đáp án.

## 5. Kết quả trước / sau bài nâng cao (Bonus C & Bonus D)

### Bài C — Đo latency tự động (`LatencyObserver` + `voice-agent latency`)

| Tiêu chí | Trước (Starter kit) | Sau (Đã triển khai Bài C) |
| --- | --- | --- |
| Cách đo latency | Bấm đồng hồ tay hoặc tự cộng TTFB rời rạc từ log terminal | `LatencyObserver` tự động bắt `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame`, ghi `latency_s` trực tiếp vào `logs/transcript-*.jsonl` |
| Phân tích nhiều phiên | Không có công cụ thống kê | Lệnh `voice-agent latency logs/transcript-*.jsonl` xuất `n`, `mean`, `p50`, `p90`, `min`, `max` cho từng file và tổng hợp |
| Kiểm thử tự động | 0 test cho latency | Thêm 6 test mới trong [`tests/test_latency.py`](../tests/test_latency.py) (gồm cả test đẩy frame Pipecat thật) |

Kết quả thực tế khi chạy `voice-agent latency` trên toàn bộ log thí nghiệm:

```text
$ voice-agent latency logs/transcript-tune0-baseline.jsonl logs/transcript-tune1-vad08.jsonl logs/transcript-tune2-compact.jsonl logs/transcript-tune3-google-41mini.jsonl logs/transcript-tune4-google-4omini.jsonl
  transcript-tune0-baseline.jsonl: n=6 | mean=5.881s | p50=6.332s | p90=7.127s | min=2.924s | max=7.438s
  transcript-tune1-vad08.jsonl: n=6 | mean=7.006s | p50=6.885s | p90=7.856s | min=6.168s | max=8.495s
  transcript-tune2-compact.jsonl: n=6 | mean=6.344s | p50=6.360s | p90=6.777s | min=5.766s | max=6.997s
  transcript-tune3-google-41mini.jsonl: n=6 | mean=5.816s | p50=5.817s | p90=6.433s | min=5.046s | max=6.525s
  transcript-tune4-google-4omini.jsonl: n=6 | mean=5.527s | p50=5.451s | p90=6.468s | min=4.581s | max=6.756s

Tổng hợp (5 file, 30 lượt): mean=6.115s | p50=6.205s | p90=7.052s | min=2.924s | max=8.495s

$ voice-agent latency logs/transcript-eval20-final.jsonl
  transcript-eval20-final.jsonl: n=20 | mean=5.724s | p50=5.907s | p90=6.583s | min=3.841s | max=6.905s

Tổng hợp (1 file, 20 lượt): mean=5.724s | p50=5.907s | p90=6.583s | min=3.841s | max=6.905s
```

### Bài D — Xử lý im lặng và kết thúc hội thoại (`on_user_turn_idle` + `USER_IDLE_TIMEOUT_SECS`)

| Tiêu chí | Trước (Starter kit) | Sau (Đã triển khai Bài D) |
| --- | --- | --- |
| Hành vi khi người dùng im lặng kéo dài | Bot chờ vô hạn cho tới khi người dùng tự ngắt WebRTC (hoặc idle timeout 300s của worker) | Sau `USER_IDLE_TIMEOUT_SECS=15.0s` (cấu hình trong `.env`), lần 1 bot nhắc *"Bạn còn câu hỏi nào không?"*, lần 2 bot chào tạm biệt và phát `EndFrame()` kết thúc sạch phiên |
| Khi người dùng nói lại | Không có trạng thái idle | `on_user_turn_stopped` tự reset bộ đếm im lặng về 0 |
| Kiểm thử tự động | 0 test cho idle | Thêm 5 test mới trong [`tests/test_idle.py`](../tests/test_idle.py) (gồm integration test với `LLMContextAggregatorPair`) |

Trích đoạn transcript kiểm chứng thực tế từ phiên chạy trình duyệt trực tiếp (`logs/transcript-5b9402f5.jsonl`, thời lượng 113,7s — gồm cả trả lời đúng, từ chối ngoài phạm vi, ngắt lời `interrupted: true` và 2 lần kích hoạt im lặng đúng sau 15 giây):

```json
{"ts": 1797072054.372, "role": "user", "text": "một tín chỉ hết bao nhiêu tiền học phí"}
{"ts": 1797072058.363, "role": "metric", "event": "turn_latency", "turn": 1, "latency_s": 3.993}
{"ts": 1797072073.084, "role": "assistant", "text": "Một tín chỉ học phí là 650 nghìn đồng...", "interrupted": false}
{"ts": 1797072078.810, "role": "user", "text": "giá vàng hôm nay bao nhiêu"}
{"ts": 1797072080.948, "role": "metric", "event": "turn_latency", "turn": 2, "latency_s": 2.138}
{"ts": 1797072091.238, "role": "assistant", "text": "Xin lỗi, mình chưa có thông tin này trong tài liệu...", "interrupted": false}
{"ts": 1797072108.854, "role": "assistant", "text": "Mất thẻ sinh viên làm lại mất 50 nghìn đồng.", "interrupted": true}
{"ts": 1797072165.222, "role": "assistant", "text": "Bạn còn câu hỏi nào không?", "idle_prompt": true, "idle_attempt": 1}
{"ts": 1797072182.916, "role": "assistant", "text": "Cảm ơn bạn đã trò chuyện. Chúc bạn một ngày tốt lành, hẹn gặp lại nhé!", "idle_prompt": true, "idle_attempt": 2}
```

# CLAUDE.md: hướng dẫn cho Claude Code trong dự án này

File này mô tả đề bài, trạng thái hiện tại của repo, quy tắc làm việc và các việc tiếp theo.
Đọc hết file này trước khi làm bất cứ việc gì.

---

## 1. Quy tắc làm việc (BẮT BUỘC)

1. **Lên plan trước, chờ duyệt rồi mới code.** Trước mỗi việc, trình bày plan ngắn gọn:
   file nào sẽ tạo hoặc sửa, hàm nào, logic chính, test nào. Sau đó DỪNG và chờ người dùng
   duyệt. Không tạo hoặc sửa file khi chưa được đồng ý.
2. **Không tự chạy `git add`, `git commit`, `git push`** (hay bất kỳ lệnh git nào làm thay đổi
   repo: `reset`, `checkout`, `rebase`, `stash`, ...). Người dùng đang học Git: sau mỗi bước,
   hãy ĐỀ XUẤT các lệnh git và commit message để người dùng tự gõ.
   Chỉ được chạy `git status`, `git diff`, `git log` khi người dùng cho phép.
3. **Không lưu file chart (PNG, JPG, SVG, ...).** Không dùng `savefig`, không ghi file ảnh.
   Biểu đồ chỉ hiển thị inline trong notebook.
4. **Không sửa dữ liệu gốc** trong `data/*.csv`. Các giá trị sai (vĩ độ -92.25, IP 156.33.341.9)
   là bẫy cố ý của đề bài. Phát hiện và xử lý chúng trong code, không sửa file CSV.
5. **Không đưa secret hay API key** vào repo. Repo này là public.
6. Sau khi sửa bất kỳ file nào trong `src/`, chạy `python -m pytest -v`. Chỉ đề xuất commit
   khi tất cả test đã pass.
7. **Commit nhỏ, mỗi commit một ý.** Manager đọc lịch sử commit để xem cách suy nghĩ phát triển.
   Định dạng message: `<scope>: <mô tả>`, với scope là `part1`, `part2`, `part3`, `docs`,
   `data`, `test` hoặc `chore`.
8. **Ngôn ngữ:** giải thích cho người dùng bằng tiếng Việt. Mọi nội dung trong repo (code,
   comment, notebook markdown, write-up, README) viết bằng tiếng Anh.
9. **Phần nhận định là của người dùng.** Đề bài chấm "your own judgment". Với verdict, mức độ
   tin cậy và kết luận, hãy đưa ra số liệu và gợi ý câu hỏi, để người dùng tự viết kết luận.
   Không tự viết hộ toàn bộ phần lập luận.
10. Giữ code đơn giản, dễ đọc, có docstring. Người dùng cần giải thích được code trong buổi
    phỏng vấn.

## 2. Môi trường

- Windows, PowerShell, VS Code.
- Python 3.12.5 trong venv `.venv`, tạo từ miniforge. Kích hoạt bằng: `.venv\Scripts\Activate.ps1`
- Thư viện (`requirements.txt`): pandas, pytest, duckdb, ipykernel. Nếu cần thêm thư viện
  (ví dụ matplotlib), hãy đề xuất trong plan trước, rồi cập nhật `requirements.txt`.
- Chạy test từ thư mục gốc: `python -m pytest -v`
- Remote: https://github.com/bapthanhtam/GeoComply-Take-home-Assignment (nhánh `main`)

## 3. Trạng thái hiện tại của repo (20/12/2026: code Part 1 đã xong)

```
Geocomly_test/
├── .gitignore                    mẫu Python của GitHub + bỏ qua drafts/ và file PDF đề bài
├── DA Intern_Assignment (1).pdf  đề bài; KHÔNG commit (đã bị .gitignore bỏ qua)
├── CLAUDE.md                     file này
├── README.md                     bản khung; viết hoàn chỉnh ở bước cuối
├── requirements.txt
├── drafts/
│   └── writeup_draft.md          bản nháp write-up; KHÔNG commit (đã bị .gitignore bỏ qua)
├── data/
│   ├── customers.csv             3 khách hàng
│   └── transactions.csv          21 giao dịch (chép nguyên từ đề, chưa sửa)
├── notebooks/
│   └── part1_evidence.ipynb      data quality, travel, SQL (DuckDB), bảng bằng chứng; ô NEW_ROWS để thêm giao dịch
├── src/
│   ├── __init__.py
│   ├── data_quality.py           validity + plausibility (land/ocean), đọc/chuẩn hóa dữ liệu
│   ├── geo.py                    haversine, tốc độ ngầm định, khoảng cách tới nhà
│   ├── links.py                  câu SQL DuckDB: device/IP/dải /24 dùng chung, lịch sử device
│   └── evidence.py               bảng bằng chứng từng giao dịch (verdict để trống)
└── tests/                        86 test, tất cả đều pass
    ├── test_data_quality.py
    ├── test_geo.py
    ├── test_links.py
    └── test_evidence.py
```

Hàm chính:
- `data_quality.py`: `prepare_transactions` (ép kiểu, chuỗi rỗng → thiếu, cột `device_key`),
  `load_transactions`, `load_customers` (thêm `usual_device_key`), `normalize_device_id`,
  `find_issues`/`flag_invalid` (cột `issues`, `has_issue`), `is_on_land`/`flag_implausible`
  (cột `plausibility_flags`, `is_implausible`), `find_table_issues` (txn_id trùng, khách lạ).
- `geo.py`: `haversine_km`, `implied_speed_kmh`, `add_travel_features(df, max_speed_kmh=900,
  min_km=100)`, `add_km_from_home` (dùng `HOME_COORDS`).
- `links.py`: `SHARED_DEVICES_SQL` (câu bắt buộc), `SHARED_IPS_SQL`, `SHARED_IP_PREFIXES_SQL`,
  `DEVICE_HISTORY_SQL`, `ip_prefix`, `run_sql(sql, txns)`.
- `evidence.py`: `build_evidence_table(txns, customers)`, `other_customers`.

Kết quả chính trên dữ liệu thật: invalid #7, #9; implausible #6; impossible travel #2→#3,
#8→#9, #20→#21; device dùng chung A8:20:66:58:8D:41 (Thao #2, #8; Lan #17–20); IP dùng chung
173.166.164.121 (Thao #4, Minh #15); dải 156.33.242.0/24 (Thao #8, Lan #17–20).

Notebook được commit KHÔNG có output (sẽ chạy lại toàn bộ ở commit cuối).

Cột của `transactions.csv`: `txn_id, customer, time_gmt7, amount_vnd, vendor, latitude, longitude, ip_address, device_id`
Cột của `customers.csv`: `customer, home, usual_device, note`

## 4. Cấu trúc mục tiêu đã thống nhất

- Các hàm tính toán để trong `src/*.py`, có unit test trong `tests/`.
- Phân tích, bảng, SQL và biểu đồ inline để trong notebook. Notebook import hàm từ `src/`.

```
src/data_quality.py            validity checks (invalid) + plausibility checks (implausible, land/ocean)
src/geo.py                     haversine distance, implied speed, km from home
src/evidence.py                ip_prefix, bảng tổng hợp bằng chứng từng giao dịch
src/signals.py                 signal mới cho Part 2
tests/test_*.py                test cho từng module trong src/
notebooks/part1_evidence.ipynb
notebooks/part2_detection.ipynb
drafts/writeup_draft.md        BẢN NHÁP write-up, bị .gitignore bỏ qua, KHÔNG BAO GIỜ commit
docs/report.(pdf|md)           report cuối (≤ 3 trang + phụ lục) do NGƯỜI DÙNG tự làm từ bản nháp
README.md                      viết CUỐI CÙNG: giới thiệu đề bài, tổng quan cách tiếp cận, cách chạy
```

Quy ước về write-up và README:
- Claude cập nhật `drafts/writeup_draft.md` sau mỗi bước: phần dữ kiện (cách làm, giả định, số
  liệu output). Phần nhận định để `TODO (you)` cho người dùng tự viết.
- Giả định ghi ở hai chỗ: docstring trong code (được commit) và mục Assumptions của bản nháp.
- Đoạn về cách dùng AI (có một chỗ không đồng ý với AI) nằm trong report, không nằm trong README.
- README không chứa giả định hay câu trả lời; chỉ trỏ tới report.

Phân loại lỗi dữ liệu (đã thống nhất):
- `issues` (invalid): giá trị không thể tồn tại, ví dụ #7 vĩ độ -92.25, #9 IP 156.33.341.9.
- `plausibility_flags` (implausible): tồn tại nhưng khó xảy ra, ví dụ #6 nằm giữa biển.
- Xử lý theo từng trường, không bỏ cả dòng; không tự sửa giá trị lỗi.
- Không code: cảnh báo IP đuôi `.0`, kiểm tra thời gian ngoài tháng 9/2020, đổi giờ địa phương
  bằng kinh độ/15 (sai vì giờ mùa hè; giờ địa phương ghi tay trong write-up).

Cell setup chuẩn cho notebook (vì notebook chạy từ trong `notebooks/`):
```python
%load_ext autoreload
%autoreload 2
import sys
from pathlib import Path
import pandas as pd
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
```
Trước các commit giữa chừng, nhắc người dùng chạy "Clear All Outputs" cho notebook. Đến commit
cuối trước khi nộp, chạy lại toàn bộ notebook để output hiển thị trên GitHub.

## 5. Việc tiếp theo (theo thứ tự)

Với mỗi bước: lên plan → chờ duyệt → code → chạy test → đề xuất lệnh git để người dùng tự commit.

0. **(Đã xong)** Tạo `drafts/writeup_draft.md`, bỏ qua `drafts/` và file PDF đề bài trong
   `.gitignore`, cập nhật CLAUDE.md.

**Bước 1–6 (code Part 1) đã xong ngày 20/12/2026**, kèm 2 commit phát sinh: tách
`prepare_transactions` khỏi `load_transactions` (để thêm giao dịch trong notebook), và coi chuỗi
rỗng là thiếu. SQL đặt trong `src/links.py` (không viết trực tiếp trong notebook) để test được.
Việc còn lại của Part 1 là phần nhận định (verdict, connections, Minh): NGƯỜI DÙNG tự viết.

1. **Gia cố `src/data_quality.py`.** `pd.to_numeric(errors="coerce")` cho amount/lat/lon; cột
   `device_key` chuẩn hóa (`normalize_device_id`: viết hoa, `-`→`:` cho MAC), giữ `device_id`
   gốc; tách "missing amount" khỏi "non-positive amount"; báo "missing IP";
   `find_table_issues(txns, customers)` cho `txn_id` trùng và khách hàng lạ. Thêm test.
   Commit: `part1: harden data-quality checks for unseen rows`
2. **Kiểm tra đất liền/biển.** Thêm `global-land-mask` (đã thử: chạy được với Python 3.12,
   numpy 2.x; trên dữ liệu thật chỉ #6 nằm trên biển). `is_on_land(lat, lon)` (NaN nếu tọa độ
   invalid), `flag_implausible(df)` tạo cột `plausibility_flags`. Hạn chế: độ phân giải ~1 km.
   Commit: `part1: add land/ocean plausibility check for coordinates`
3. **Notebook Part 1, phần mở đầu.** `notebooks/part1_evidence.ipynb`: cell setup, đọc dữ liệu,
   bảng `issues`, `plausibility_flags`, `find_table_issues`. Chừa cell markdown cho người dùng.
   Commit: `part1: add evidence notebook with data-quality output`
4. **`src/geo.py` và test.** `haversine_km`, `add_travel_features(df, max_speed_kmh=900,
   min_km=100)` thêm `prev_txn_id`, `km_from_prev`, `hours_from_prev`, `speed_kmh`,
   `impossible_travel`; `km_from_home` với `HOME_COORDS` (trung tâm TP.HCM, Hà Nội: giả định).
   Quyết định đã duyệt: tọa độ invalid → NaN cho dòng đó, dòng sau so với giao dịch hợp lệ gần
   nhất; thời gian = 0 và khoảng cách > 0 → `inf`; chỉ gắn cờ khi > 900 km/h VÀ > 100 km.
   Chạy thử trước: dữ liệu thật gắn cờ {3, 9, 21}. Lưu ý: cờ đánh dấu một CẶP giao dịch (#21 là
   giao dịch của Lan ở nhà, bất thường nằm ở #20), nên phải hiển thị `prev_txn_id`.
   Commit: `part1: add haversine distance and implied-speed features`
5. **SQL bằng DuckDB** (trong notebook): device dùng bởi > 1 khách hàng (theo `device_key`).
   Bổ sung (ghi rõ): IP trùng chính xác, IP cùng dải /24, lịch sử device trên mọi khách hàng.
   Commit: `part1: add DuckDB queries for shared devices and IPs`
6. **`src/evidence.py`: bảng tổng hợp bằng chứng.** `ip_prefix`, `build_evidence_table`. Cột:
   is_usual_device, loại device, issues, plausibility_flags, km_from_home, prev_txn_id,
   speed_kmh, impossible_travel, shared_device_with, shared_ip_or_prefix_with. Cột `verdict`,
   `confidence`, `note_if_error_removed` để trống cho NGƯỜI DÙNG tự điền.
   Commit: `part1: add per-transaction evidence table`
7. **Notebook Part 2.** Tính precision và recall cho Rule A, Rule B và tổ hợp A+B (dựa trên
   các con số trong đề), so với năng lực review 300 giao dịch/ngày. Chỉ trình bày số liệu,
   phần lựa chọn rule để người dùng tự quyết.
8. **`src/signals.py` và test:** signal mới mà người dùng chọn từ Part 1. Hỏi người dùng muốn
   chọn signal nào trước khi code.
9. **Part 3 trong bản nháp:** sơ đồ agent bằng Mermaid, bảng tools, grounding check, system
   prompt ≤ 300 từ, test cases và metrics. Người dùng tự viết nội dung lập luận; Claude hỗ trợ
   cấu trúc và góp ý. Người dùng tự làm report cuối từ bản nháp và commit report đó.
10. **README (viết cuối cùng):** giới thiệu đề bài, tổng quan cách tiếp cận, cấu trúc repo, cách
   cài đặt và chạy (Python 3.12, venv, `pip install -r requirements.txt`, `python -m pytest`,
   mở notebook), và trỏ tới report.
11. **Hoàn thiện:** chạy lại mọi notebook, chạy toàn bộ test, kiểm tra không có secret và không
   có file ảnh, rồi đề xuất commit cuối.

---

## 6. Đề bài (tóm tắt đầy đủ từ "DA Intern_Assignment.pdf")

**Intern Case Study: Account Takeover at GeoTech.** Đề kiểm tra cách suy luận về gian lận và
cách biến suy luận đó thành code chạy được. Dữ liệu có các bẫy chỉ suy nghĩ cẩn thận mới thấy.

**Bối cảnh:** tháng 9/2020, Thao thấy nhiều giao dịch lạ trên sao kê và nhờ GeoTech giúp. GeoTech
lấy thêm hoạt động của hai khách hàng khác bị hệ thống gắn cờ cùng tháng. Nhiệm vụ: tìm hiểu
chuyện gì thực sự đã xảy ra, cách phát hiện nó, và cách một AI assistant có thể giúp analyst
làm việc này nhanh hơn.

**Thời gian:** 3–4 giờ, nộp trong 3 ngày (Part 1 khoảng 90 phút, Part 2 khoảng 45 phút, Part 3
khoảng 60 phút). Part 1 và 2 bắt buộc dùng Python; một câu cần SQL. Part 3 chỉ thiết kế. Nếu
thiếu thời gian: nộp những gì đã có và nói sẽ làm gì tiếp; đề coi trọng lập luận rõ ràng hơn
việc làm đủ mọi thứ.

**AI tools:** được dùng, nhưng phải nói đã dùng ở đâu và chỗ nào không đồng ý với AI.

**Tiêu chí đánh giá:** đặt câu hỏi với dữ liệu trước khi tin nó; tách bằng chứng mạnh khỏi bằng
chứng yếu; nói "I can't tell" khi đó là câu trả lời trung thực; kết luận có code đơn giản, đã
được test, làm chứng cứ; giải thích để analyst có thể hành động.

**Khách hàng:**
- **Thao:** ở TP.HCM, usual device F4:5C:89:A3:03:A7. Báo "a huge amount" giao dịch lạ trong
  tháng 9 nhưng không nói cụ thể giao dịch nào.
- **Minh:** ở TP.HCM, usual device 3C:22:FB:10:4A:91. Đi công tác nước ngoài và dùng VPN công
  ty. Rule của ngân hàng gắn cờ và khóa thẻ của anh ngày 12/9. Anh không khiếu nại gian lận.
- **Lan:** ở Hà Nội, usual device D8:BB:2C:71:0E:5A. Chỉ khiếu nại một giao dịch (#20).

**Giao dịch:** xem `data/transactions.csv`. Mọi thời gian đều theo giờ Việt Nam (GMT+7), bất
kể giao dịch diễn ra ở đâu.

### Part 1: Read the evidence (35%)
1. **Verdicts:** với mỗi giao dịch, đưa ra verdict (fraud / legit / can't tell), mức độ tin
   cậy, và bằng chứng quan trọng nhất. Chỉ ra giá trị nào là lỗi dữ liệu chứ không phải dấu
   hiệu gian lận, và chúng có làm đổi verdict không.
2. **Connections:** ba vụ có liên quan nhau không? Xếp từng mối liên hệ là bằng chứng mạnh hay
   yếu, và nhận định ngân hàng khóa thẻ Minh có đúng không.
3. **Code it:** script Python ngắn để gắn cờ giá trị không hợp lệ, và tính khoảng cách cùng tốc
   độ ngầm định so với giao dịch trước đó của từng khách hàng. Thêm một câu SQL (DuckDB hoặc
   SQLite) liệt kê các device được dùng bởi hơn một khách hàng. Dùng kết quả để củng cố câu trả
   lời.

### Part 2: Think like a detection designer (25%)
GeoTech có 50.000 giao dịch/ngày, khoảng 200 giao dịch là fraud đã xác nhận. Analyst review
được 300 giao dịch/ngày.

| Rule | Logic | Flagged/ngày | Confirmed fraud trong số bị flag |
|---|---|---|---|
| A | IP country khác GPS country | 1,500 | 150 |
| B | New device + first purchase at this vendor + amount > 3× trung bình của khách hàng | 250 | 90 |

1. **Choose a rule:** với 300 lượt review/ngày, triển khai A, B, cả hai hay không cái nào? Lập
   luận bằng precision và recall. Nêu thông tin còn thiếu có thể làm đổi câu trả lời. Giải
   thích vì sao dựa vào báo cáo của khách hàng để xác định "confirmed fraud" có thể gây hiểu sai
   (liên hệ Part 1).
2. **Add a signal:** đề xuất một signal mới từ Part 1 mà cả hai rule đều không bắt được, và cài
   đặt nó thành một hàm Python. Khi nào nó gắn cờ nhầm khách hàng vô tội, và một đường dây gian
   lận sẽ thích nghi với nó ra sao?

### Part 3: Design the AI investigation agent (40%), không cần code
AI agent đã viết bản tóm tắt sau cho khiếu nại #20 của Lan:
> Verdict: FRAUD (confidence 98%). Transaction #20 was made in Washington, D.C. at 8:50 PM local
> time, an unusual hour for this customer. Device A8:20:66:58:8D:41 has never been seen on any
> account before. IP 156.33.242.9 is a known VPN address. The customer has a history of
> chargebacks. Recommended action: block the device and close the customer's account.

1. **Review it:** xét từng câu: chấp nhận câu nào, bác câu nào, vì sao? Verdict có đúng không?
   Lập luận có đúng không? Thiếu bằng chứng quan trọng nào?
2. **Design the flow:** mô tả từng bước một agent tốt hơn sẽ xử lý một giao dịch bị khiếu nại,
   từ lúc nhận case đến lúc trả kết quả. Chỉ rõ chỗ gọi tool, chỗ tự kiểm tra output, và chỗ
   dừng lại để chuyển cho người.
3. **Define the tools:** tối đa 5 tool. Mỗi tool nêu tên, input, output, và lỗi nào trong bản
   tóm tắt trên nó sẽ ngăn được. Giải thích vì sao agent không bao giờ được tự tính khoảng cách
   hay thời gian.
4. **Design the grounding check:** cách tự động bắt các khẳng định bịa hoặc sai. Áp dụng vào
   bản tóm tắt trên: check sẽ bắt được gì, và vẫn có thể bỏ sót gì.
5. **Write the instructions:** system prompt ≤ 300 từ, gồm định dạng output (verdict:
   fraud / legit / needs_human, confidence, evidence trích dẫn từ tool, recommended action),
   những điều agent không bao giờ được làm, và khi nào phải chuyển case cho người.
6. **Trust it:** 3 test case cần chạy trước khi analyst tin dùng agent (ít nhất một case có
   đáp án đúng là "can't tell"), và 2 chỉ số sẽ theo dõi.

### Nộp bài và phỏng vấn
- Chỉ nộp qua Git: repo GitHub public. Không nhận zip hay email.
- Repo phải có: README hướng dẫn chạy code; code Part 1 và 2 với ít nhất một unit test cho
  phần data-quality checks; write-up (Markdown hoặc PDF, tối đa 3 trang) gồm câu trả lời và
  sơ đồ agent flow (bảng verdict Part 1 có thể để ở phụ lục); không có API key hay secret.
- Commit trong lúc làm: người chấm đọc lịch sử commit, nên một commit cuối duy nhất là tín hiệu
  yếu.
- Nêu rõ giả định ở chỗ dữ liệu không rõ ràng.
- Thêm một đoạn ngắn về cách dùng AI tools, gồm một chỗ không đồng ý với AI.
- Phỏng vấn 60 phút: 15 phút trình bày câu trả lời, 15 phút xem code, 30 phút thảo luận. Họ sẽ
  thêm một giao dịch hoặc một thông tin mới, yêu cầu chạy lại code và hỏi kết luận có thay đổi
  không. Vì vậy code phải dễ chạy lại với dữ liệu mới.

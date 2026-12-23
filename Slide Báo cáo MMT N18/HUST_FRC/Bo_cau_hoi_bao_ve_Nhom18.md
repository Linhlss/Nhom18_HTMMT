# Bộ câu hỏi bảo vệ của Nhóm 18

Đáp án viết để **nói được ngay**, mỗi câu khoảng 15–25 giây. Hãy nói bằng lời của mình, đừng đọc thuộc. Câu hỏi kỹ thuật sâu hơn nằm ở cuối [kịch bản chung](Kich_ban_trinh_bay_Nhom18.md).

Dấu ⭐ là câu cả bốn người đều phải trả lời được.

## Quy tắc khi trả lời

1. **Trả lời thẳng trước, giải thích sau.** Câu đầu tiên phải là đáp án.
2. **Đã đo thì nói số. Chưa đo thì nói chưa đo.** Không đoán.
3. **Không nói quá.** Không nói "dùng được cho ngân hàng thật" hay "mô phỏng 3.000 người".
4. **Người phụ trách trả lời trước,** người khác chỉ bổ sung khi cần.

**Khi bí, dùng một trong ba câu:**

- "Dạ, phần này nhóm em chưa đo nên chưa dám kết luận."
- "Cô cho em xin nhắc lại câu hỏi để trả lời đúng ý ạ."
- "Phần này bạn … phụ trách, em xin mời bạn trả lời."

## Bảy con số phải thuộc

| Con số | Ý nghĩa |
|---|---|
| **208 → 100 ms** | P95 ở 8 luồng, từ A (chung đường) sang B (chia đường) |
| **51,75%** | Mức giảm P95 của thí nghiệm chính, 3 cặp ở 8 luồng |
| **20,97 Mbit/s** | Lượng dữ liệu nhận được, A và B như nhau |
| **5,5 và 171 ms** | Thời gian tại máy chủ và ngoài máy chủ, A ở 8 luồng |
| **446** | Gói rơi ở đoạn Leaf 2 → Spine 1, đoạn sau không rơi |
| **80% trong 3 giây** | Điều kiện đầu tiên để cảnh báo |
| **24 lượt, 12 cặp** | Quy mô thí nghiệm chính |

---

# Phần A. Câu cô có thể hỏi

## A1. Về đề tài và đóng góp

### ⭐ 1. Tóm tắt đề tài trong 30 giây.

> Khi trợ lý AI của ngân hàng trả lời chậm giờ cao điểm, khó biết chậm do máy chủ hay do mạng. Nhóm em xây NetLab, một công cụ trên mạng thử nghiệm, giúp kỹ sư tìm đường nghi nghẽn, thử chia sang đường khác rồi đo lại. Ở mức tải cao nhất của thí nghiệm chính, thời gian chờ P95 giảm khoảng 52% mà dữ liệu vẫn về đủ.

### ⭐ 2. AI nằm ở đâu trong đề tài?

> Đề tài thuộc hướng mạng phục vụ AI, không phải dùng AI để điều khiển mạng. Nhóm em nghiên cứu lưu lượng hỏi đáp của dịch vụ AI, với câu hỏi ngắn và câu trả lời lớn. Máy chủ AI được giả lập, còn cảnh báo dùng luật có ngưỡng rõ ràng.

**Đừng nói:** "Hệ thống dùng AI để phát hiện nghẽn."

### ⭐ 3. Chia đường thì đương nhiên nhanh hơn, cần gì chứng minh?

> Dạ, khi tải cao thì hướng kết quả dễ đoán. Điều nhóm em muốn biết là khi nào nên chia, được lợi bao nhiêu và nhận ra bằng cách nào. Kết quả cho thấy không phải lúc nào cũng có lợi. Khi chỉ một chi nhánh gửi, B không cải thiện nhất quán. Khi Spine 2 cũng bận, NetLab không đề xuất đổi.

### ⭐ 4. Đóng góp của nhóm là gì?

> Nhóm em không đề xuất thuật toán chia tải mới. Đóng góp là một quy trình chạy trọn vẹn: tạo tải, tìm chỗ nghi nghẽn, đề xuất, kỹ sư xác nhận, đổi đường và đo lại. Kèm theo là bộ số liệu gốc để người khác tính lại được.

### 5. Đề tài có đơn giản quá không?

> Mô hình thì nhỏ, nhóm em chủ động giữ nhỏ để biết chênh lệch đến từ đâu. Phần nhóm đầu tư là phép đo: 24 lượt có đối chứng, bắt gói tin để chứng minh đường đi, và tính lại được toàn bộ bảng từ dữ liệu gốc.

### 6. Vì sao chọn ngân hàng? Có số liệu ngân hàng thật không?

> Dạ không. Ngân hàng là tình huống giả định, vì dễ hình dung: có giờ cao điểm và có khách đang chờ. Phạm vi của nhóm là công việc của kỹ sư mạng trong trung tâm dữ liệu, không phải nghiệp vụ cho vay hay chuyển tiền.

### 7. Sản phẩm này áp dụng cho ngân hàng thật được chưa?

> Chưa ạ. NetLab hiện viết cho mạng 2 spine, 2 leaf. Thứ có thể áp dụng là cách làm: tách chậm do máy chủ hay do mạng, tìm đúng đoạn, xem đường kia còn chỗ không rồi đo lại. Lên mạng lớn thì phải mở rộng phần đề xuất và đổi đường.

## A2. Về kiến thức mạng

### ⭐ 8. Spine–Leaf là gì? Khác mạng ba tầng thế nào?

> Spine–Leaf có hai tầng switch. Leaf nối với các máy, spine nối các leaf, và mỗi leaf nối tới mọi spine. Nhờ vậy giữa hai leaf luôn có nhiều đường dài bằng nhau. Mạng ba tầng truyền thống gồm truy cập, tập hợp và lõi, xếp theo hình cây. Một số đường dự phòng ở đó có thể bị chặn để tránh vòng lặp.

### ⭐ 9. A và B khác nhau ở điểm nào?

> Cùng một mạng, chỉ khác luật chỉ đường. A cho cả hai chi nhánh đi chung qua Spine 1. B giữ chi nhánh 1 ở Spine 1 và chuyển chi nhánh 2 sang Spine 2. Hai spine có thông số giống hệt nhau.

### 10. B có phải ECMP không?

> Không ạ. ECMP chia luồng bằng hàm băm. B gán cố định theo mạng con của chi nhánh bằng luật OpenFlow. Nhóm em chọn cách cố định để biết chắc luồng nào đi đường nào và kiểm chứng được.

### 11. Dữ liệu đi qua những tầng nào?

> Câu trả lời là bản tin ở tầng ứng dụng. TCP cổng 8000 chia thành nhiều đoạn. IPv4 chọn chặng kế tiếp. Tầng liên kết đóng thành khung Ethernet để đi qua các switch. Máy nhận bóc ngược lại từng lớp.

### 12. Switch là thiết bị tầng 2, sao lại chọn đường theo địa chỉ IP?

> Vì nhóm em dùng Open vSwitch với luật OpenFlow. Luật này đọc được địa chỉ IPv4 trong gói để chọn cổng ra, còn gói vẫn được chuyển dưới dạng khung Ethernet.

### 13. Hai đường song song thì có bị lặp vòng không?

> Có nguy cơ, nên nhóm em không dùng chế độ tự học và phát tràn của switch. Mọi đường đi đều được khai báo bằng luật, gói không khớp luật sẽ bị loại. Riêng ARP luôn đi theo một cây qua Spine 1 để không tạo vòng.

### 14. P95 là gì? Vì sao không dùng trung bình?

> P95 là mốc mà ít nhất 95% yêu cầu hoàn tất trong khoảng thời gian đó. Trung bình có thể đẹp trong khi một số người phải chờ rất lâu. P95 cho thấy nhóm chờ lâu đó.

### 15. RTT, độ trễ truyền và thời gian phản hồi khác nhau thế nào?

> RTT là thời gian một gói nhỏ đi rồi về, khi mạng rảnh khoảng 4,4 ms. Độ trễ truyền là thời gian đẩy hết dữ liệu ra một cổng, với 64 KiB qua 25 Mbit/s là khoảng 21 ms. Thời gian phản hồi là tổng thời gian giao dịch viên phải chờ, gồm cả xếp hàng và xử lý.

### ⭐ 16. Vì sao P95 giảm một nửa mà goodput không đổi?

> Vì hai cấu hình nhận cùng một lượng việc và đều trả lời đủ. B không làm tăng dữ liệu, chỉ làm giảm xếp hàng. Giống siêu thị mở thêm quầy: số khách như cũ, nhưng chờ ngắn hơn.

### 17. Tải trung bình mới 84%, sao đã phải xếp hàng?

> Vì câu trả lời đến theo đợt. Mỗi 200 ms có 8 câu trả lời được hẹn cùng lúc. Một đường 25 Mbit/s cần khoảng 168 ms để chuyển hết cả đợt, nên câu đến sau phải chờ dù trung bình đường chưa đầy.

## A3. Về số liệu và phương pháp

### ⭐ 18. 1 KiB, 64 KiB, 5 ms và 25 Mbit/s lấy từ đâu?

> Dạ, do nhóm em chọn, không lấy từ ngân hàng thật. Câu hỏi 1 KiB cỡ một đoạn văn ngắn. Câu trả lời 64 KiB cố ý lớn, tương đương khoảng 500 câu, để ít luồng đã tạo được nghẽn. Máy chủ 5 ms cố ý nhanh để thấy rõ phần chậm do mạng. Các kích thước này giữ từ lần chạy thử và dùng như nhau cho A và B.

### ⭐ 19. Chọn số như vậy có phải để kết quả đẹp không?

> Nhóm em chọn điều kiện để tạo ra nghẽn, không chọn kết quả. Các số mili giây đều đo từ gói tin thật chạy trên mạng ảo. Nhóm cũng báo cả chỗ không đẹp: ở 2 luồng, P99 trung bình của B còn tăng từ 67,0 lên 82,3 ms.

### 20. Giảm 100 ms thì ai nhận ra?

> Dạ, riêng 100 ms thì khó nhận ra. Khác biệt rõ là lúc quá tải. Trong một lượt gửi gấp đôi, A không kịp trả lời yêu cầu nào trong 2.400 yêu cầu, còn B trả lời đủ.

**Nếu cô hỏi chạy lại có ra như vậy không:** "Nhóm em chạy lại ba lần trên máy khác, A trả lời được khoảng 8%, không phải 0. B vẫn đủ. Kết luận A quá tải không đổi."

### 21. Lặp ba lần có đủ không?

> Đủ để thấy xu hướng, chưa đủ cho kết luận thống kê mạnh. Ở 2, 4 và 8 luồng, cả ba lần đều cùng chiều. Mức giảm cũng lớn hơn dao động 10,83% khi A và B đi cùng đường.

### 22. Ngưỡng 80%, gấp đôi và 90% ở đâu ra?

> Từ các lượt chạy thử của nhóm. Ở 8 luồng, lúc bận nhất B ở mức 43–48%, A ở mức 88–98%, nên 80% nằm giữa hai vùng. Đây là ngưỡng cho mạng thử nghiệm này, nhóm em chưa kiểm chứng trên dữ liệu độc lập.

### 23. Làm sao chắc chậm là do mạng, không phải do máy chủ?

> Nhóm em ghi bốn mốc thời gian của từng câu hỏi. Từ 1 lên 8 luồng, thời gian tại máy chủ vẫn khoảng 5–6 ms, còn phần ngoài máy chủ tăng từ 25 lên 171 ms. Phần ngoài máy chủ còn lẫn một ít chi phí phần mềm, nên nhóm đối chiếu thêm với độ bận của đường và gói rơi.

### 24. Làm sao chứng minh gói tin đi đúng đường?

> Bằng hai cách. Nhóm đọc bộ đếm của luật OpenFlow, và bắt gói TCP ở cả hai spine. Ở A, Spine 2 không có gói ứng dụng nào. Ở B, gói của chi nhánh 2 chỉ xuất hiện ở Spine 2.

### 25. Vì sao có hai lượt bị loại?

> Một lượt A thiếu số đo của đường truyền, một lượt B gửi muộn 158 ms trong khi ngưỡng là 100 ms. Nhóm em đo lại và ghi rõ trong báo cáo. Nguyên nhân gốc chưa xác định được.

### 26. Vì sao RQ2 chỉ đạt một phần?

> Vì ngưỡng được chọn trên chính mạng này. NetLab báo ở cả ba lượt A 8 luồng và không báo ở 21 lượt còn lại, nhưng nhóm em chưa có dữ liệu độc lập để tính tỷ lệ báo sai và bỏ sót.

## A4. Về cách làm việc nhóm

### ⭐ 27. Nhóm có dùng AI để làm bài không?

> Dạ có. Nhóm em dùng Codex và Claude Code để hỗ trợ viết mã, kiểm thử, soạn báo cáo và slide. Nhóm có lưu nhật ký các yêu cầu và cách kiểm tra lại trong kho mã. Báo cáo đã nộp chưa nhắc phần này, nhóm em xin bổ sung.

**Đừng nói:** "AI chỉ sửa lỗi nhỏ." Nhật ký ghi rõ mức độ hỗ trợ.

### ⭐ 28. Em làm phần nào? Giải thích lại phần của bạn bên cạnh.

Mỗi người chuẩn bị một câu về phần của mình và một câu về phần người khác.

| Người | Phần phụ trách | Một câu phải giải thích được |
|---|---|---|
| Linh | Hạ tầng mạng, luật A/B, đổi đường có xác nhận | A và B khác nhau ở luật chỉ đường, không khác thiết bị |
| Hải | Tạo tải, chạy thực nghiệm, giao diện | Gửi theo lịch cố định để A và B nhận cùng lượng việc |
| Duy | Thu số đo, cảnh báo, đề xuất, so sánh | Cảnh báo cần đường bận lâu và câu trả lời bị ảnh hưởng |
| Hiếu | Kiểm thử, bắt gói, soát dữ liệu | Ping được chưa chứng minh gói đi đúng đường |

### 29. Nếu làm lại hoặc có thêm thời gian, các em sẽ làm gì?

> Ưu tiên của nhóm em là thêm spine và so với một cơ chế đa đường khác như ECMP. Tiếp theo là cho các luồng gửi lệch giờ nhau, vì người dùng thật không hỏi đồng loạt. Cuối cùng là dữ liệu mới để kiểm tra ngưỡng cảnh báo.

---

# Phần B. Câu các nhóm khác có thể hỏi

Các nhóm thường hỏi từ góc nhìn đề tài của họ. Giữ thái độ cởi mở, trả lời ngắn, không so hơn kém.

## B1. Câu ngắn

### ⭐ 30. Sao không dùng học máy để phát hiện nghẽn?

> Vì mạng nhỏ và nhóm em chưa có dữ liệu có nhãn để huấn luyện. Luật ngưỡng thì giải thích được ngay cho kỹ sư vì sao có cảnh báo. Khi có nhiều dữ liệu hơn, học máy là hướng đáng thử.

### 31. Sao không cho hệ thống tự học cách chọn đường, ví dụ học tăng cường?

> Mạng của nhóm em chỉ có hai lựa chọn A và B, nên học tăng cường chưa cần thiết. Nhóm cũng chủ động để kỹ sư quyết định, vì đổi đường sai có thể làm gián đoạn dịch vụ. Với mạng nhiều đường và thay đổi liên tục thì cách đó hợp lý hơn.

### 32. Nếu lưu lượng được mã hóa thì NetLab còn đo được không?

> Độ bận của đường và gói rơi vẫn đo được, vì không cần đọc nội dung. Bốn mốc thời gian thì ghi ở ứng dụng hai đầu, không phải bằng cách nghe lén trên đường. Nhóm em chưa thử với TLS nên chưa có số liệu.

### 33. Bảo mật của hệ thống ra sao? Ai cũng đổi đường được à?

> Không ạ. Phần giao diện không có quyền đổi mạng. Phải có mã truy cập, và kỹ sư phải dừng tải rồi xác nhận. Lệnh đổi đường do một tiến trình riêng thực hiện. Đây là mức bảo vệ cho mạng thử nghiệm, nhóm chưa làm phân quyền từng người.

### 34. Sao dùng Mininet mà không dùng NS-3?

> Mininet chạy phần mềm mạng thật của Linux và Open vSwitch, nên gói TCP và luật OpenFlow là thật. NS-3 mô phỏng theo sự kiện, dễ mở rộng quy mô và không phụ thuộc tốc độ máy. Đổi lại, số đo của nhóm em có thể bị ảnh hưởng khi máy ảo bận.

### 35. Chạy hết trong một máy ảo thì số liệu có tin được không?

> Nhóm em có kiểm soát nhiễu: đảo thứ tự chạy, lặp ba lần, dùng mức 1 luồng làm đối chứng, và loại cả lượt nếu có yêu cầu gửi muộn quá 100 ms. Vì vậy so sánh A với B thì tin được trong điều kiện này. Còn số mili giây thì không áp dụng cho mạng thật.

### 36. Khác gì các công cụ giám sát có sẵn?

> Công cụ giám sát thường cho biết đường nào bận. NetLab ghép độ bận của đường với thời gian chờ của từng câu hỏi, rồi cho thử đổi đường và đo lại ở cùng mức tải. Đổi lại, NetLab chỉ dùng cho mạng thử nghiệm nhỏ.

**Đừng nói** NetLab tốt hơn một sản phẩm cụ thể. Nhóm chưa so sánh với sản phẩm nào.

### 37. Sao không tăng băng thông cho xong?

> Tăng băng thông cũng giải quyết được, nhưng tốn thiết bị. Ở đây đường thứ hai đã có sẵn mà đang trống, nên thử tận dụng trước là hợp lý. Nhóm em chưa so sánh hai cách này.

### 38. Nếu một spine hỏng thì sao?

> Về cấu trúc thì vẫn còn đường khác. Nhưng NetLab chưa tự chuyển đường khi có sự cố, đó là hướng phát triển. Hiện hệ thống chỉ phát hiện kiểm tra không đạt và thử quay về cấu hình trước.

### 39. Thêm spine, thêm leaf thì có phải làm lại từ đầu không?

> Không làm lại hết. Phần tạo tải và điều khiển được tách khỏi sơ đồ mạng. Phải sửa sơ đồ, luật chỉ đường, luật đề xuất và giao diện, rồi đo lại. Nhóm em chưa thực hiện bước này.

### 40. Mức tải của các bạn tương đương bao nhiêu người?

> Số đo thật là 40 yêu cầu mỗi giây. Nếu giả sử mỗi người hỏi một câu mỗi phút thì tương đương khoảng 2.400 người. Đây chỉ là quy đổi để dễ hình dung, nhóm em không mô phỏng từng người.

### 41. Con số 3.000 nhân viên có phải là quy mô các bạn đã thử không?

> Không ạ. 3.000 là bối cảnh giả định ở đầu bài. Thử nghiệm dùng hai máy khách ảo tạo tối đa 8 luồng trong thí nghiệm chính.

### 42. Đang có người dùng mà đổi đường thì có rớt kết nối không?

> Nhóm em chưa đo trường hợp đó. NetLab bắt dừng tải trước khi đổi, để mỗi lượt đo chỉ thuộc một cấu hình. Đổi đường khi đang có tải nằm trong hướng phát triển.

### 43. Bao giờ thì B tệ hơn A?

> Ở 1 luồng, hai bên đi cùng đường nên có lúc A nhanh hơn, có lúc B nhanh hơn. Ở 2 luồng, P99 trung bình của B cao hơn A. Ngoài ra, nếu Spine 2 đang bận thì chuyển sang chưa chắc có lợi, nên NetLab không đề xuất.

## B2. Câu dài, hỏi xoáy

Đáp án nói khoảng 30–45 giây. Nhắc lại ý chính của câu hỏi trước khi đáp, và công nhận phần đúng của người hỏi.

### 44. Hải · Chạy A rồi mới chạy B trên cùng một máy ảo, làm sao biết B nhanh hơn là nhờ chia đường mà không phải vì lúc đó máy ảo rảnh hơn?

> Nhóm mình kiểm soát bằng bốn cách. Một, A và B dùng cùng cấu hình tải, cùng phiên mạng, có 10 giây khởi động trước khi đo. Hai, lặp ba lần và đảo thứ tự ở lần thứ hai. Ba, lượt nào có yêu cầu gửi muộn quá 100 ms thì loại cả lượt. Bốn, dùng mức 1 luồng làm đối chứng, vì khi đó A và B đi cùng đường. Ở mức đó, chênh lệch lớn nhất là 10,83%. Còn ở 8 luồng, cả ba cặp đều giảm từ 47% đến 54%, vượt xa mức dao động đó.

### 45. Duy · NetLab cảnh báo cả hai đoạn Leaf 2 → Spine 1 và Spine 1 → Leaf 1, dựa vào đâu nói phải kiểm tra đoạn đầu trước?

> Dựa vào gói rơi: 446 gói ở đoạn đầu và 0 ở đoạn sau. Điều này cũng hợp lý về cấu trúc. Hai máy chủ đổ vào Leaf 2 bằng hai đường 100 Mbit/s, nhưng cổng ra chỉ 25, nên dữ liệu dồn lại ở đó. Sang Spine 1, dữ liệu vào đã bị giới hạn ở 25 và đi ra cũng 25, nên ít phải xếp hàng. Nhóm mình chỉ nói "ưu tiên kiểm tra", vì chưa đo trực tiếp thời gian gói nằm trong hàng đợi.

### 46. Duy · Ở 4 luồng NetLab không cảnh báo, nhưng sang B thì P95 vẫn giảm 44%. Vậy luật có bỏ sót nghẽn không?

> Có lợi khi chia đường và có nghẽn kéo dài là hai chuyện khác nhau. Ở 4 luồng, lúc bận nhất đường mới khoảng 43% và không có gói rơi. Câu trả lời chậm có thể vì về cùng đợt nên phải chờ nhau trong chốc lát. Luật của nhóm nhắm vào nghẽn kéo dài, nên không báo là đúng thiết kế. Bạn nói đúng một điểm: nếu người dùng vẫn kêu chậm, kỹ sư có thể chủ động thử B. Nhóm mình cũng chưa có dữ liệu độc lập để tính tỷ lệ bỏ sót.

### 47. Hiếu · Tám câu trả lời, mỗi câu 21 ms, chung đường là 168 ms, chia đôi là 84 ms. Tính tay đã ra giảm một nửa, vậy đo làm gì?

> Phép tính đó cho biết kết quả đo có hợp lý không, và nó khá khớp: thời gian chờ trung bình đo được là 176 ms ở A và 92 ms ở B. Nhưng tính tay bỏ sót nhiều thứ. Nó không cho biết P95 của A dao động từ 185 đến 232 ms giữa các lần chạy, có 446 gói rơi, hay ở 2 luồng P99 trung bình của B lại tăng từ 67 lên 82 ms. Ngoài ra, thực tế kỹ sư không biết trước có bao nhiêu câu trả lời về cùng lúc, nên phải đo.

### 48. Hải · Người dùng thật đợi có câu trả lời rồi mới hỏi tiếp. Sao lại gửi đều 200 ms một lần? Như vậy có làm A trông tệ hơn thực tế không?

> Một người thì đúng là đợi, nhưng nhiều người thì không đợi nhau. Mỗi luồng của nhóm mình không phải một người, mà là một dòng yêu cầu gộp lại. Nếu bắt chờ, khi A chậm thì máy khách sẽ tự gửi ít đi, tức là A được giảm việc và trông tốt hơn thật. Gửi theo lịch giữ cho A và B nhận cùng lượng việc. Hạn chế là các luồng gửi cùng thời điểm nên tải dồn thành đợt, khá nặng. Thử cho các luồng gửi lệch giờ nhau là hướng phát triển của nhóm.

---

# Cách luyện

1. **Mỗi người học trước 12 câu có dấu ⭐** và bảy con số.
2. **Hỏi chéo:** một người đóng vai cô, chọn ngẫu nhiên 5 câu. Trả lời quá 30 giây là quá dài, riêng câu 44–48 được tới 45 giây.
3. **Luyện câu bí:** cố ý hỏi một câu không có trong bộ này, tập nói "nhóm em chưa đo phần đó" thật bình tĩnh.

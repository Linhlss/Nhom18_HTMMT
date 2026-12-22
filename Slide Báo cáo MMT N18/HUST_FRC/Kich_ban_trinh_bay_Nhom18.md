# Kịch bản trình bày chung của Nhóm 18

**NetLab và bài toán giám sát, đánh giá mạng Spine–Leaf cho lưu lượng suy luận AI**\
Hệ thống và Mạng máy tính (MI4060) · [Mở bản trình chiếu](Nhom18_Slide_Bao_Cao_HUST.pdf)

| Người trình bày | Slide | Nội dung | Thời gian dự kiến |
|---|---|---|---|
| TV1 · Trần Bùi Tùng Linh | [1–7](Nhom18_Slide_Bao_Cao_HUST.pdf#page=1) | Bài toán và nguyên mẫu NetLab | 5 phút 15 giây |
| TV2 · Đinh Nghĩa Hải | [8–12](Nhom18_Slide_Bao_Cao_HUST.pdf#page=10) | Thiết kế phép đo trên NetLab | 4 phút 45 giây |
| TV3 · Nguyễn Văn Duy | [13–18](Nhom18_Slide_Bao_Cao_HUST.pdf#page=16) | Cảnh báo và điều chỉnh mạng | 5 phút 15 giây |
| TV4 · Vương Mạnh Hiếu | [19–24](Nhom18_Slide_Bao_Cao_HUST.pdf#page=23) | Kiểm chứng hiệu quả phân luồng | 4 phút 45 giây |

*Dự kiến cả nhóm nói khoảng 20 phút. Ước tính theo 210 tiếng/phút sau khi quy đổi số và ký hiệu sang lời đọc, cộng khoảng 3 giây mỗi slide để chỉ hình và chuyển trang. Phần phản biện tính riêng.*

*Kịch bản dùng số slide từ 1 đến 24. Bản PDF có thêm 4 trang ngăn phần không tính vào số slide. Các liên kết trong bảng mở slide đầu tiên của mỗi người. Những dòng in nghiêng trong ngoặc vuông là chỉ dẫn, không đọc thành lời.*

**Phân biệt các lượt đo khi tập nói**

- **Chạy thử để chọn nhịp gửi, trang 6.** Ở cấu hình A với 8 luồng, mỗi luồng gửi 10 yêu cầu/giây. Có 512/1.360 yêu cầu thành công, tính cả 2 giây khởi động và 15 giây đo. Lượt này nằm ngoài thí nghiệm chính.
- **Thí nghiệm chính ngày 10/12, trang 6, 13, 16 và 21–22.** Mỗi luồng gửi 5 yêu cầu/giây. Nhóm ghi nhận 13.500 yêu cầu hoàn tất trong 24 lượt hợp lệ, ghép thành 12 cặp A/B. Ở 8 luồng, P95 trung bình giảm từ 208,03 xuống 100,38 ms, tương ứng **51,75%**.
- **Thiết lập và kiểm tra ghép cặp, trang 8 và 12.** Ảnh cấu hình 15 giây và ca ghép sai minh họa cách dùng NetLab. Thí nghiệm chính đo 30 giây sau 10 giây khởi động. Hai lượt bị loại trong thí nghiệm chính có lý do riêng.
- **Bắt gói kiểm tra đường đi, trang 19.** Cặp bắt gói dùng để xác minh c1 và c2 đi nhánh nào. Các số P95 ở trang 20 và 21 lấy từ hai bộ dữ liệu khác.
- **Kiểm chứng giao diện ngày 12/12, trang 7, 18 và 20.** Hai lượt 8 luồng minh họa thao tác trên NetLab. P95 giảm từ 184,8 xuống 97,2 ms, tương ứng **47,4%**.

*Phép thử quá tải bổ sung ở phần phản biện trang 22 có thời lượng khác lượt chạy thử trang 6. Khi được hỏi, hãy nêu rõ thời lượng đo và có tính giai đoạn khởi động hay không.*

## Phần 1 · Trần Bùi Tùng Linh

### Trang 1 · Giới thiệu NetLab

Kính chào cô và các bạn. Em là Trần Bùi Tùng Linh, đại diện Nhóm 18. Hôm nay, nhóm em xin giới thiệu NetLab, nguyên mẫu nhóm xây dựng để giám sát và đánh giá mạng Spine–Leaf phục vụ các ứng dụng suy luận AI.

Nếu người dùng báo rằng trợ lý AI trả lời chậm, một kỹ sư mạng sẽ dựa vào đâu để quyết định có nên chuyển bớt lưu lượng sang đường khác?

### Trang 2 · Nội dung trình bày

Em sẽ bắt đầu với tình huống ở một quầy giao dịch. Tiếp đó, Hải sẽ trình bày cách đo trên NetLab. Duy sẽ giải thích khi nào hệ thống cảnh báo và đề xuất đổi tuyến. Cuối cùng, Hiếu sẽ kiểm tra hiệu quả sau khi đổi.

*[Mở trang ngăn cách Phần 1, không đánh số. Dừng một nhịp rồi chuyển sang trang 3.]*

### Trang 3 · Vì sao trợ lý AI trả lời chậm lúc 8 giờ 30?

*[Đọc câu hỏi trên màn hình rồi nhìn về phía người nghe.]*

“Hồ sơ vay thế chấp cần những giấy tờ gì?” Một giao dịch viên vừa gửi câu hỏi này cho trợ lý AI nội bộ. Trước mặt bạn ấy, khách hàng đang chờ được hướng dẫn.

Trong tình huống giả định của nhóm, ngân hàng có 3.000 nhân viên. Lúc vài người dùng thử, trợ lý trả lời gần như ngay lập tức. Đến 8 giờ 30, nhiều chi nhánh cùng mở cửa. Một số giao dịch viên chờ đến khi hệ thống báo hết thời gian chờ.

Nhóm AI ghi nhận GPU hoạt động trung bình khoảng 40%. Nhóm mạng vẫn ping được tới máy chủ và mức sử dụng trung bình của các cổng còn thấp. Nhưng chỉ với những số liệu này, hai đội chưa thể kết luận điều gì xảy ra lúc nhiều câu trả lời lớn cùng truyền về các chi nhánh.

### Trang 4 · Một nhánh có thể nghẽn khi nhánh kia còn rảnh

Trong nghiên cứu PLB, các tác giả so sánh cổng lên bận nhất và cổng rảnh nhất trên cùng một switch tại Google. Khoảng một phần ba số lần đo cho thấy chênh lệch trên 10 điểm phần trăm. Như vậy, lưu lượng có thể phân bố lệch giữa các đường song song.

*[Chỉ vào hàng đợi tại cổng ra.]*

Giả sử nhiều câu trả lời cùng đi qua một cổng như trên hình. Gói đến sau phải chờ gói trước. Khi bộ đệm đầy, cổng còn có thể bỏ gói. Trong khi đó, một đường khác vẫn có thể còn rảnh.

Nếu chuyển bớt phản hồi sang đường còn rảnh, liệu giao dịch viên có nhận được câu trả lời sớm hơn? Đó là điều nhóm em muốn kiểm chứng.

### Trang 5 · Khi nào chia tải giúp người dùng bớt chờ?

Với cấu hình A, hai máy khách dùng chung một nhánh. Với B, mỗi máy dùng một nhánh riêng. Để biết khi nào chia tải có lợi, nhóm đặt ra ba câu hỏi.

*[Đi theo từng hàng của bảng. Mỗi câu hỏi ở bên trái dẫn tới một chức năng ở bên phải.]*

Thứ nhất, nếu cứ tăng số luồng đi chung một nhánh, thời gian chờ thay đổi thế nào? Nhóm cần tạo được nhiều mức tải và đo từng yêu cầu. Chẳng hạn, P95 bằng 200 mili giây nghĩa là ít nhất 95% yêu cầu hoàn tất trong vòng 200 mili giây.

Thứ hai, nếu người dùng chờ lâu, kỹ sư nên kiểm tra liên kết nào? Chỉ nhìn P95 thì chưa biết. Nhóm cần đối chiếu thời gian truyền phản hồi với tải trên từng cổng và goodput, tức lượng dữ liệu hữu ích mà ứng dụng nhận được mỗi giây.

Thứ ba, nếu chia tải, thời gian chờ và tải đỉnh có giảm mà vẫn giữ được goodput không? Muốn trả lời, nhóm phải tạo lại cùng lượng yêu cầu trên B và so sánh với A.

### Trang 6 · Nhóm chọn thông số mô phỏng cho NetLab thế nào?

NetLab tự sinh lưu lượng trên mạng ảo mười nút để tái hiện lúc nhiều phản hồi cùng về một cổng. Nhóm không dùng dữ liệu doanh nghiệp hay chạy mô hình AI thật.

*[Chỉ hai mức băng thông ở đầu trang.]*

Ba nghìn nhân viên chỉ là bối cảnh giả định. Nhóm giới hạn mỗi nhánh ở 25 megabit mỗi giây, bằng một phần tư tốc độ đường biên. Nhờ vậy, nhánh có thể gần bão hòa khi đường biên còn dư băng thông.

*[Chỉ ba dòng Đầu vào ở bên trái, rồi chuyển ngang sang Đầu ra ở bên phải.]*

Với yêu cầu 1 KiB và phản hồi 64 KiB, tải tập trung ở chiều về. Máy chủ giả lập chờ 5 mili giây ở cả A và B để giữ cùng điều kiện xử lý. NetLab dựa vào độ trễ, goodput và tải từng liên kết để cảnh báo, đề xuất thử B khi đủ điều kiện và so sánh A với B.

*[Chỉ dòng chạy thử, rồi lần theo bảng từ một đến tám luồng.]*

Khi thử A với tám luồng, mỗi luồng gửi mười yêu cầu mỗi giây. Tải dự kiến gần 42 megabit mỗi giây, vượt giới hạn nhánh. Tính cả khởi động, chỉ 512 trong 1.360 yêu cầu thành công.

Vì vậy, nhóm giảm nhịp gửi của mỗi luồng xuống năm yêu cầu một giây. Từ một luồng đối chứng, nhóm tăng gấp đôi lên hai, bốn rồi tám luồng. Khi đó tải dự kiến chiếm gần 84% dung lượng nhánh mà nhóm vẫn nhận đủ phản hồi.

Thí nghiệm chính có 13.500 yêu cầu hoàn tất trong 24 lượt, ghép thành 12 cặp A và B. Vậy từ một lượt A, kỹ sư biết được gì?

### Trang 7 · Kỹ sư thấy gì trên màn hình Giám sát của NetLab?

Đây là màn hình Giám sát trong lần kiểm tra riêng ngày 12 tháng 12, ngoài 12 cặp vừa nêu.

Ở cấu hình A, tám luồng cùng qua Spine 1. Ứng dụng vẫn nhận đủ dữ liệu theo lịch gửi, nhưng P95 lên tới 184,8 mili giây.

*[Chỉ hai dòng Cảnh báo rồi chỉ dòng Khuyến nghị trên ảnh.]*

Khi đối chiếu thời gian truyền với tải từng chiều, NetLab phát hiện hai liên kết trên đường phản hồi có dấu hiệu nghẽn. Sau khi kiểm tra nhánh qua Spine 2, hệ thống đề xuất thử B.

Kỹ sư có thể bỏ qua để giữ nguyên mạng. Nếu muốn thử, kỹ sư dừng tải và xác nhận. Khi đó NetLab mới đổi tuyến và kiểm tra kết nối.

Từ lượt A, kỹ sư đã có lý do để thử B. Nhưng người dùng có bớt chờ không? Em xin mời bạn Hải trình bày cách nhóm đo lại ở cùng mức tải.

## Phần 2 · Đinh Nghĩa Hải

*[Mở trang ngăn cách Phần 2, không đánh số, khi Linh chuyển lời. Hải bắt đầu ở trang 8.]*

### Trang 8 · Kỹ sư thiết lập một lượt đo trên NetLab ra sao?

Em cảm ơn Linh. Nếu sau khi đổi đường, máy khách lại gửi ít yêu cầu hơn thì người dùng có thể bớt chờ chỉ vì tải đã giảm. Để so sánh công bằng, nhóm em giữ nguyên lịch gửi ở cả A và B.

*[Chỉ số luồng, tốc độ từng luồng và thời lượng đo trong ảnh bên trái.]*

Trên màn hình Thực nghiệm, kỹ sư chọn tám luồng. Mỗi luồng gửi năm yêu cầu một giây, tổng cộng là 40 yêu cầu mỗi giây. Ảnh này minh họa thao tác với một lượt đo 15 giây.

Trong thí nghiệm chính, nhóm dành 10 giây khởi động rồi đo 30 giây. Mỗi luồng có 150 yêu cầu trong khoảng đo. NetLab ghi thời điểm gửi và nhận từng bản tin, đồng thời đọc bộ đếm cổng sau mỗi khoảng một giây.

Nếu phản hồi đầu tiên chưa về mà đã đến lượt gửi tiếp, máy khách sẽ làm gì?

### Trang 9 · NetLab giữ nhịp gửi ngay cả khi phản hồi về chậm

Ở quầy giao dịch, trong lúc một người đang chờ câu trả lời, đồng nghiệp vẫn có thể gửi yêu cầu khác. Nhóm mô phỏng cách gửi này bằng lịch vòng hở.

*[Lần theo trục thời gian từ mốc 0 đến 200 ms. Chỉ dấu đỏ ở 250 ms.]*

Giả sử phản hồi đầu tiên về ở mốc 250 mili giây. Nếu đợi nó rồi mới gửi tiếp, yêu cầu thứ hai sẽ muộn 50 mili giây. Với NetLab, máy khách vẫn gửi theo lịch ở mốc 200 mili giây. Như vậy, cấu hình chậm hơn vẫn phải nhận cùng lượng công việc.

Điểm quan trọng là cả tám luồng cùng được hẹn gửi mỗi 200 mili giây. Trung bình có 40 yêu cầu mỗi giây, nhưng lịch gửi tập trung thành từng đợt. Tám phản hồi, mỗi phản hồi 64 KiB, tạo thành một đợt 512 KiB. Vậy cả đợt đi chung một cổng hay được chia sang hai cổng?

### Trang 10 · Khi nào cấu hình B thực sự dùng cả hai nhánh?

*[Đi từ a1 và a2 lên Leaf 2, theo mũi tên đỏ sang Spine 1. Chỉ hai nhóm cột A và B trong bảng.]*

Hai máy chủ nối vào Leaf 2, mỗi máy có đường truyền 100 megabit mỗi giây. Từ đây, mỗi nhánh đi tiếp chỉ có 25 megabit mỗi giây. Với A, cả hai máy khách đều nhận phản hồi qua Spine 1. Với B, luật OpenFlow tĩnh theo mạng con chuyển c2 sang Spine 2 ở cả hai chiều. Đường của c1 giữ nguyên.

Ở dòng đầu, chỉ có c1 gửi nên hai cấu hình dùng cùng đường. Đây là phép đối chứng. Ở hai, bốn và tám luồng, hai máy khách cùng gửi và mỗi máy tạo một nửa tải.

Nhìn dòng cuối, A dồn gần 21 megabit mỗi giây vào một nhánh. Với B, mỗi nhánh chỉ còn khoảng 10,49. Mỗi cổng của Leaf 2 chuyển một nửa đợt phản hồi.

*[Chỉ dòng 512 KiB và 256 KiB bên dưới sơ đồ.]*

Nếu cả tám phản hồi cùng sẵn sàng, riêng việc truyền 512 KiB qua một cổng 25 megabit mỗi giây cần khoảng 168 mili giây. Đợt tiếp theo đã được hẹn cách đợt trước 200 mili giây. Như vậy, các phản hồi vẫn có thể phải chờ nhau dù tải trung bình còn dưới dung lượng nhánh.

Đây là phép tính cho cả đợt. Vậy nhóm đo thời gian chờ của từng yêu cầu như thế nào?

### Trang 11 · NetLab tách thời gian xử lý tại máy chủ như thế nào?

*[Lần theo sơ đồ từ t₀ đến t₃. Dừng ở đoạn màu đỏ giữa t₁ và t₂.]*

Máy khách và máy chủ đều chạy trên cùng máy ảo và dùng chung đồng hồ. NetLab dựa vào mã yêu cầu để ghép bốn thời điểm trong hai nhật ký.

Máy khách bắt đầu gửi ở t₀ và nhận đủ phản hồi ở t₃. Đó là toàn bộ thời gian người dùng chờ. Ở giữa, máy chủ nhận đủ yêu cầu tại t₁ và chuẩn bị đóng gói phản hồi tại t₂. Khoảng này bao gồm cả xếp hàng và xử lý, nên có thể dài hơn mức chờ giả lập năm mili giây.

Với từng yêu cầu, nhóm trừ thời gian thực đo tại máy chủ khỏi tổng thời gian chờ. Phần dư vẫn gồm chi phí phần mềm ở hai đầu. Để xem riêng chiều về, NetLab đối chiếu khoảng từ t₂ đến t₃ với tải trên các cổng mà phản hồi đi qua.

### Trang 12 · Nhóm chọn những cặp A/B nào để phân tích?

Để biết B giúp ích ở mức tải nào, nhóm thử B ở cả bốn mức, kể cả khi NetLab chưa đề xuất đổi đường. Mỗi mức lặp ba lần. Trước khi so sánh, nhóm kiểm tra hai việc.

*[Chỉ dòng trạng thái dưới từng ảnh ở cột trái, rồi chuyển sang cột phải.]*

Đầu tiên, hai lượt có tương ứng với nhau không? Ảnh trên cho thấy cùng tám luồng nhưng khác cấu hình tải nên NetLab từ chối. Cặp dưới dùng lại cùng cấu hình. NetLab còn kiểm tra phiên mạng, đường đi và nhịp gửi thực tế. Sau khởi động, từng luồng phải đạt ít nhất 95% tốc độ mục tiêu.

Tiếp theo, nhóm kiểm tra từng lượt trong thí nghiệm chính. Chỉ cần một yêu cầu phát muộn quá 100 mili giây so với lịch, nhóm đo lại cả lượt. Đây là độ trễ lúc gửi, khác với thời gian đợi phản hồi.

Một lượt A thiếu số đo liên kết và một lượt B gửi muộn 158 mili giây. Sau khi chạy lại, nhóm có 24 lượt hợp lệ trong 26 lượt đã chạy, ghép thành 12 cặp.

Nếu ứng dụng vẫn nhận đủ dữ liệu, có khi nào người dùng vẫn phải đợi lâu hơn? Em xin mời bạn Duy trình bày kết quả trên A và cách NetLab phát hiện dấu hiệu nghẽn.

## Phần 3 · Nguyễn Văn Duy

*[Mở trang ngăn cách Phần 3, không đánh số, khi Hải chuyển lời. Duy bắt đầu ở trang 13.]*

### Trang 13 · RQ1. Trên một nhánh, thời gian chờ thay đổi ra sao?

Em cảm ơn Hải. Mỗi dòng là trung bình ba lượt trên A.

*[Chỉ goodput ở tám luồng, rồi so sánh P95 ở dòng đầu và dòng cuối.]*

Ở tám luồng, ứng dụng nhận đủ 20,97 megabit mỗi giây. Nếu chỉ tính dữ liệu ứng dụng thì tải chiếm gần 84% dung lượng nhánh. Bộ đếm cổng ghi nhận gần 86% vì còn tính cả phần đầu gói. Khi tăng từ một lên tám luồng, P95 tăng từ 34,7 lên 208 mili giây, gần sáu lần. Cũng ở tám luồng, nhóm bắt đầu thấy gói rơi.

Dựa vào bốn mốc thời gian Hải vừa giới thiệu, nhóm tính phần dư cho từng yêu cầu rồi mới lấy trung bình. Thời gian trung bình tại máy chủ giảm nhẹ, trong khi phần dư tăng mạnh. Với câu hỏi thứ nhất, người dùng chờ lâu hơn dù ứng dụng nhận đủ dữ liệu. Vậy cổng nào đáng kiểm tra trước?

### Trang 14 · Khi nào NetLab phát cảnh báo nghi nghẽn?

P95 phản ánh thời gian chờ ở máy khách. Để khoanh vùng, nhóm cần biết các phản hồi qua một liên kết có thường bị chậm khi cổng bận hay không.

*[Chỉ điều kiện ở cột trái rồi chuyển sang hai dấu hiệu bên phải.]*

NetLab tìm liên kết có mức sử dụng một chiều đạt ít nhất 80% trong ba khoảng liên tiếp, mỗi khoảng gần một giây. Sau đó, hệ thống chỉ xét các bản tin đi qua liên kết ấy, đúng chiều và trong cùng khoảng thời gian.

NetLab cần thêm dấu hiệu truyền chậm hoặc nhận thiếu. Với truyền chậm, nhóm dùng trung vị, tức P50, để vài bản tin chậm bất thường ít ảnh hưởng đến kết luận. Ngưỡng là gấp đôi mốc một luồng cùng cỡ bản tin. Với nhận thiếu, goodput phải dưới 90% mức dự kiến và thiếu hơn một đợt gửi.

Mỗi dấu hiệu cần ít nhất 20 mẫu để đánh giá. Nếu chưa đủ căn cứ để xác nhận hay loại trừ, hệ thống báo thiếu dữ liệu. Vậy tại sao đã có số đo thời gian truyền rồi mà vẫn phải kiểm tra tải?

### Trang 15 · Vì sao phản hồi chậm chưa đủ để báo nghẽn?

*[Chỉ 85 ms bên trái và 43% bên phải.]*

Ở bốn luồng trên A, trung vị thời gian truyền phản hồi là khoảng 85 mili giây. Trong lượt hiệu chỉnh một luồng, nhóm đo được 23,86 mili giây. Như vậy, phản hồi đã vượt ngưỡng gấp đôi, trong khi đỉnh tải chỉ khoảng 43%.

Các phản hồi có thể phải chờ nhau trong một đợt như Hải vừa mô tả, rồi cổng lại rảnh. Chỉ nhìn thời gian truyền thì chưa biết cổng có bận kéo dài hay không.

*[Chuyển xuống hai dòng về các lượt chạy thử.]*

Trong các lượt thử tám luồng, đỉnh tải của B cao nhất khoảng 48%, còn A thấp nhất khoảng 88%. Nhóm đặt ngưỡng 80% giữa hai vùng và yêu cầu ba khoảng liên tiếp để lọc các đợt tăng ngắn.

Riêng goodput, các đợt về lệch giữa hai khoảng đo có thể làm tỷ lệ này vượt 100%. Khi chưa quá tải, mức thấp nhất quan sát được là 93%. Nhóm chọn ngưỡng dưới 90% và cho phép một đợt về muộn. Các ngưỡng này được chọn cho mạng thử nghiệm của nhóm.

### Trang 16 · RQ2. Hai chặng cùng có cảnh báo, kiểm tra cổng nào trước?

Nhóm dùng luật phiên bản 3 phân tích lại 24 lượt đã thu với phiên bản 2. Chỉ ba lượt A ở tám luồng có cảnh báo, cả ba đều ở chiều phản hồi.

Trong các khoảng cảnh báo, P50 chiều về cao gần gấp bảy lần mốc một luồng. Goodput vẫn đạt ngưỡng, nên dấu hiệu xác nhận ở đây là truyền chậm.

*[Lần theo hai chặng trong bảng từ Leaf 2 qua Spine 1 đến Leaf 1.]*

Cả hai chặng cùng mang những phản hồi chậm. Thời gian đo ở hai đầu chưa cho biết gói phải chờ tại cổng nào. Nhìn vào bộ đếm trong cả ba lượt, chặng đầu có 446 gói rơi, chặng sau không có gói rơi. Vì vậy, với câu hỏi thứ hai, nhóm ưu tiên kiểm tra cổng ra của Leaf 2 hướng tới Spine 1.

Đã có cảnh báo thì có nên chuyển bớt tải ngay không?

### Trang 17 · Khi nào NetLab đề xuất chuyển bớt tải sang Spine 2?

Khi cả hai máy khách cùng phát tải trên A và Spine 1 có dấu hiệu nghẽn, NetLab còn xét hai điều kiện.

Đỉnh tải trên từng liên kết của Spine 2 phải dưới 50% để còn dư hơn nửa dung lượng. Đỉnh tải của mỗi máy khách phải dưới 20% đường truyền 100 megabit mỗi giây. Mức này tương ứng với 80% dung lượng một nhánh.

*[Đối chiếu hai dòng đầu, sau đó chỉ dòng cuối.]*

Khi đạt các điều kiện này, NetLab đề xuất thử B như ở trang 7. Nhưng nếu tải nền trên một liên kết của Spine 2 đã lên tới 63,21%, hệ thống vẫn cảnh báo ở Spine 1 và không đề xuất B. Ở ca cuối, NetLab thiếu mốc tham chiếu và goodput vẫn đủ nên chưa thể kết luận.

Hai ngưỡng này giúp chọn khi nào nên thử. Để biết phương án có hiệu quả, kỹ sư vẫn cần đo lại.

### Trang 18 · Ai quyết định đổi tuyến trên NetLab?

Kỹ sư có quyền chọn Bỏ qua và giữ A. Nếu muốn thử B, kỹ sư cần dừng tải và xác nhận trên giao diện.

*[Chỉ thông báo đỏ ở ảnh trái. Sau đó chỉ “Profile B” và “verify · Hoàn tất” bên phải. Đây là hai ca kiểm tra riêng.]*

Trong phép thử bên trái, dù đã tích ô xác nhận, NetLab vẫn chặn thao tác vì một lượt đo đang chạy. Như vậy, mỗi lượt chỉ ghi nhận dữ liệu của một cấu hình.

Ở phép thử bên phải, NetLab đã cài luật OpenFlow và xác minh B. Cả tám hướng ping đều thành công. Nếu kiểm tra thất bại, hệ thống thử khôi phục cấu hình cũ.

Ping cho biết các máy còn liên lạc được. Vậy các gói của c2 có thực sự đi qua Spine 2 chưa? Em xin mời bạn Hiếu trình bày cách kiểm tra đường đi và hiệu quả sau khi chuyển.

## Phần 4 · Vương Mạnh Hiếu

*[Mở trang ngăn cách Phần 4, không đánh số, khi Duy chuyển lời. Hiếu bắt đầu ở trang 19.]*

### Trang 19 · Sau khi áp dụng B, c2 có đi đúng nhánh không?

Em cảm ơn Duy. Để biết c2 có đi đúng nhánh, nhóm kiểm tra chính các gói tin của ứng dụng.

Trong 24 lượt chính, nhóm đọc bộ đếm của từng luật OpenFlow. Mỗi khi một gói khớp với luật, bộ đếm tương ứng tăng lên. Nhóm còn thực hiện riêng một cặp tám luồng để bắt gói TCP trên cổng 8000 ở cả hai nhánh.

*[Chỉ dòng A rồi đến ô c2 trên dòng B.]*

Với A, gói của cả hai máy khách xuất hiện trên Spine 1. Không có gói ứng dụng trên Spine 2 trong khoảng bắt. Sang B, c1 vẫn qua Spine 1, còn yêu cầu và phản hồi của c2 chỉ xuất hiện trên Spine 2. Đường đi thực tế khớp với thiết kế.

Bây giờ ta biết các gói đã đi đúng tuyến. Còn người ở quầy giao dịch có nhận câu trả lời sớm hơn không?

### Trang 20 · P95 giảm 47,4% trong cặp minh họa ngày 12/12

Để xem kỹ sư kiểm tra hiệu quả ra sao, em xin quay lại lượt A ở trang 7 mà Linh đã giới thiệu. Đây là cặp minh họa trên giao diện ngày 12 tháng 12, tách riêng với cặp dùng để bắt gói vừa rồi. Khi ấy, cả hai chặng qua Spine 1 đều có cảnh báo.

Sau khi chuyển c2 sang Spine 2 và kiểm tra kết nối, nhóm chạy B với cùng cấu hình tám luồng rồi mở màn hình So sánh A/B.

*[Chỉ hai cột bằng nhau bên trái, sau đó chỉ hai cột khác chiều cao bên phải.]*

Ở cả hai lượt, ứng dụng đều nhận đủ 20,97 megabit mỗi giây. Trong khi đó, P95 giảm từ 184,8 xuống 97,2 mili giây, tương ứng 47,4%. Lượt B cũng không còn cảnh báo.

Đây là kết quả của một cặp minh họa. Để xem mức cải thiện có lặp lại hay không, mời cô và các bạn xem 12 cặp của thí nghiệm chính.

### Trang 21 · RQ3. Chia tải làm giảm P95 ở 2, 4 và 8 luồng

*[Chỉ dòng ngày 10/12, sau đó chỉ điểm đối chứng một luồng trên đồ thị.]*

Đây là kết quả cho câu hỏi thứ ba, lấy từ thí nghiệm chính ngày 10 tháng 12. Mỗi điểm là trung bình P95 của ba lượt. Ở một luồng, cả A và B cùng qua Spine 1. Qua ba lần lặp, có lúc A nhanh hơn, có lúc B nhanh hơn.

Ở hai và bốn luồng, dù A chưa có cảnh báo, cả sáu cặp đều có P95 thấp hơn trên B. Mức giảm lần lượt khoảng 38% và 44%. Nhớ lại đợt gửi đồng thời ở trang 9, khi chia sang hai cổng, các phản hồi có thể bớt phải chờ nhau. Nhóm cần đo trực tiếp thời gian xếp hàng để kiểm chứng giả thuyết này.

*[Chỉ hàng tám luồng và hai điểm cuối của đồ thị.]*

Ở tám luồng, tải đỉnh trung bình giảm từ gần 93% xuống khoảng 44%. So sánh P95 trung bình của ba lượt A với ba lượt B, thời gian giảm từ 208,03 xuống 100,38 mili giây, tức 51,75%. Từng cặp trong ba lần lặp đều cho thấy P95 giảm, mức giảm dao động từ khoảng 47% đến 54%. Goodput giữ nguyên trong cả chín cặp mà B dùng hai nhánh.

Như vậy, ngay cả khi NetLab chưa cảnh báo, nếu người dùng vẫn phản ánh chậm, kỹ sư có thể chủ động thử B và đo lại.

### Trang 22 · Kết luận, hạn chế và hướng phát triển

*[Quay lại câu hỏi ở quầy giao dịch lúc 8 giờ 30.]*

Nếu giao dịch viên đang chờ câu trả lời về hồ sơ vay thế chấp, kỹ sư nên kiểm tra gì trước? Nhóm em đề xuất đo thời gian tại máy chủ rồi đối chiếu với tải và số gói rơi trên từng cổng ở chiều trả lời.

Trong NetLab, cách làm này giúp nhóm khoanh vùng cổng ra của Leaf 2 hướng tới Spine 1. Khi nhánh còn lại đủ điều kiện để thử, kỹ sư có thể xác nhận đổi đường và kiểm tra xem thời gian chờ có giảm mà vẫn nhận đủ dữ liệu hay không.

Mức giảm P95 là 51,75% ở ba cặp tám luồng. Nhóm mới thử trên mạng mười nút, mỗi nhánh 25 megabit mỗi giây, với tải giả lập theo đợt. Với cùng lượng dữ liệu trên đường một gigabit mỗi giây, tải dự kiến chỉ chiếm khoảng 2,1% dung lượng. Muốn dự báo hiệu quả tại ngân hàng, nhóm cần dữ liệu thực tế, thử thêm nhiều mức băng thông và thay đổi lịch gửi.

Nhóm cũng sẽ đo thời gian xếp hàng và dùng dữ liệu mới có vị trí nghẽn đã biết để đánh giá cảnh báo sai và bỏ sót. Hiện NetLab phân tích sau mỗi lượt. Kỹ sư phải dừng tải và xác nhận trước khi đổi tuyến. Giám sát liên tục và thử tự đổi tuyến trong lúc có tải là hướng phát triển tiếp theo.

### Trang 23 · Tài liệu tham khảo

Đây là các tài liệu nhóm sử dụng. Cô và các bạn có thể đối chiếu số liệu chính ở mục hai và các bước kiểm chứng trên NetLab ở mục bốn.

### Trang 24 · Cảm ơn cô và các bạn!

Phần trình bày của Nhóm 18 xin kết thúc tại đây. Chúng em cảm ơn cô và các bạn đã lắng nghe. Nhóm em xin mời cô và các bạn đặt câu hỏi về NetLab.

---

## Dự phòng khi phản biện

*Chỉ mở nội dung liên quan đến câu hỏi. Các số trang dưới đây theo số trên slide, bỏ qua 4 trang ngăn cách.*

### TV1 · Bài toán và nguyên mẫu

**Trang 3–4. Có phải một phần ba yêu cầu tại Google bị nghẽn?**

Tỷ lệ một phần ba tính trên số lần đo mức sử dụng các cổng lên của cùng một switch. Trong những lần đo đó, mức sử dụng cao nhất và thấp nhất chênh nhau hơn 10 điểm phần trăm. Kết quả này gợi ý một giả thuyết về phân bố tải. Tình huống ngân hàng, thời điểm 8 giờ 30 và mức sử dụng GPU đều do nhóm đặt ra để minh họa.

**Trang 6. Ngân hàng có 3.000 nhân viên mà cả mạng nội bộ chỉ có 25 Mbit/s sao?**

Thưa cô, 3.000 là số nhân viên trong tình huống giả định ở đầu bài. Nhóm em chưa có dữ liệu để ước tính băng thông thực tế của ngân hàng. Trong NetLab, 25 Mbit/s là giới hạn nhóm đặt cho từng liên kết giữa leaf và spine ở mỗi chiều. Các liên kết biên đều có giới hạn 100 Mbit/s.

Với chênh lệch đó, nhóm có thể đưa một nhánh lên gần đầy tải trong khi đường biên vẫn còn dư băng thông. Khi ấy nhóm đo xem chuyển bớt phản hồi sang nhánh còn rảnh có giúp người dùng bớt chờ không. Muốn đánh giá một ngân hàng cụ thể, nhóm cần biết sơ đồ mạng, dung lượng từng đường, lưu lượng nền và số yêu cầu đồng thời vào giờ cao điểm.

**Trang 6 và 10. Vì sao nhóm chọn đúng 25 Mbit/s thay vì 50 hay 100 Mbit/s?**

Nhóm đặt dung lượng mạng trước, rồi mới chạy thử để chọn nhịp gửi. Ở Leaf 2, hai đường từ máy chủ có tổng dung lượng 200 Mbit/s. Hai nhánh đi tiếp có tổng dung lượng 50 Mbit/s, tức 25 Mbit/s mỗi nhánh. Tỷ lệ bốn trên một này tạo điều kiện để các gói phản hồi phải chờ nhau ở cổng ra. Việc có nghẽn hay không còn tùy tải thực tế.

Chẳng hạn, tám luồng trong thí nghiệm chính tạo tải phản hồi dự kiến 20,97 Mbit/s. Trên A, lượng này chiếm 83,9% của một nhánh 25 Mbit/s. Nếu giữ nguyên tải và giả sử nhánh có dung lượng 50 hoặc 100 Mbit/s, tỷ lệ tương ứng chỉ còn 41,9% hoặc 21,0%. Hai tỷ lệ sau là phép tính minh họa. Nhóm chưa chạy đối chứng ở hai mức băng thông đó để kết luận 25 Mbit/s là tối ưu.

*[Nếu cô hỏi cách kiểm tra giới hạn, mở [cấu hình 10 liên kết](../../topology/model.py#L28) và [nhật ký kiểm tra HTB](../../evidence/qa/2026-12-10/verify-network/tc.json). Nhóm dùng công cụ tc của Linux để kiểm tra giới hạn ở hai đầu mỗi liên kết. Bốn liên kết Leaf–Spine có tám đầu đặt 25 Mbit/s. Sáu liên kết biên có mười hai đầu đặt 100 Mbit/s.]*

**Trang 6 và 21. Nếu mạng thật dùng đường 1 Gbit/s thì P95 có còn giảm 51,75% không?**

Thưa cô, nhóm em chưa có cơ sở để dự báo mức giảm đó. Nếu giữ nguyên tải 20,97 Mbit/s thì trên một nhánh 1 Gbit/s, tải dự kiến chỉ chiếm khoảng 2,1% dung lượng. Mức giảm 51,75% được đo ở tám luồng trên mạng thử nghiệm với mỗi nhánh 25 Mbit/s.

Để kiểm tra ảnh hưởng của băng thông, nhóm có thể lặp lại cả A và B ở nhiều mức dung lượng. Tại mỗi mức, cần giữ cùng lịch gửi giữa A và B, đo lại tải từng cổng, P95 và goodput. Ngay cả khi tăng tải để giữ cùng tỷ lệ sử dụng, thời gian truyền một bản tin và thời gian chờ trong hàng đợi vẫn có thể khác.

**Trang 6. Các thông số này có sát với một trợ lý AI thực tế không?**

Thưa cô, nhóm em chưa có nhật ký của ngân hàng để khẳng định các thông số tạo tải này đại diện cho trợ lý AI đang vận hành. Điều nhóm muốn kiểm tra là khi nhiều phản hồi lớn cùng đi qua một nhánh, việc chia sang hai nhánh có giúp giảm thời gian chờ hay không.

Nhóm đặt kích thước bản tin và thời gian chờ ở máy chủ, rồi giữ chúng như nhau khi so sánh A và B. Riêng nhịp gửi được chọn sau khi chạy thử trên đường 25 Mbit/s. Kết quả cho biết cách phân luồng ảnh hưởng đến độ trễ trong kịch bản đã thử. Để đánh giá mức độ phù hợp với một ngân hàng cụ thể, nhóm cần đo nhịp tra cứu theo thời gian, số lượt đồng thời, kích thước bản tin theo hai chiều và thời gian xử lý ở hệ thống đó, sau đó chạy lại phép so sánh.

**Trang 6. Dữ liệu thuộc công ty nào? Căn cứ nào cho 1 KiB và 64 KiB?**

NetLab tự sinh bản tin TCP. Câu hỏi vay thế chấp ở phần đầu chỉ minh họa tình huống sử dụng. Dữ liệu Google ở trang 4 minh họa hiện tượng tải lệch giữa các cổng. Nhóm không lấy nhật ký của Google hay của một ngân hàng để đặt kích thước bản tin.

Nhóm giữ hai kích thước đã dùng ở lần thử. Yêu cầu 1 KiB giúp tải chiều đi thấp. Phản hồi 64 KiB tạo tải tập trung ở chiều về. Với 40 yêu cầu mỗi giây, tải ứng dụng dự kiến lần lượt là 0,33 và 20,97 Mbit/s. Sự chênh lệch này giúp nhóm quan sát đường phản hồi. Nhóm chưa chứng minh hai kích thước đó là điển hình hoặc tối ưu.

**Trang 6. Một câu trả lời AI có thực sự dài 64 KiB hay gấp 64 lần câu hỏi không?**

64 KiB là tổng kích thước bản tin ứng dụng mà NetLab gửi, gồm phần đầu bản tin, thông tin mô tả và dữ liệu đệm. Nhóm không gửi văn bản do một mô hình sinh ra. Tỷ lệ 64 lần chỉ có trong kịch bản này. Nếu kích thước thay đổi, nhóm cần tính lại tải và đo lại mốc tham chiếu thời gian truyền cho cỡ bản tin mới.

*[Nếu cô hỏi về tài liệu đối chiếu, xem [Splitwise, mục III.A và Hình 3](https://www.microsoft.com/en-us/research/uploads/prodnew/2023/12/Splitwise_ISCA24.pdf#page=3). Tác giả ghi nhận độ dài đầu vào và đầu ra biến thiên trên dịch vụ Azure. Nghiên cứu đo bằng token. Nhóm không dùng số token đó để suy ra số byte hoặc chọn tham số NetLab.]*

**Trang 6 và 11. Tại sao chọn 5 ms? Đó có phải thời gian suy luận của AI không?**

Nhóm chưa đo thời gian suy luận của mô hình AI. Trong chương trình giả lập, máy chủ chờ 5 ms trước khi chuẩn bị phản hồi. Nhóm giữ khoảng chờ này như nhau ở A và B để hạn chế ảnh hưởng của thay đổi phía máy chủ. Mốc 5 ms được giữ từ lần chạy thử. Nhóm chưa có dữ liệu cho thấy nó sát với thời gian xử lý của trợ lý thật.

Thời gian tại máy chủ còn gồm thời gian xếp hàng và sai lệch khi tiến trình được hệ điều hành cho chạy lại. Nhóm đo trực tiếp từ lúc máy chủ nhận đủ yêu cầu đến lúc chuẩn bị trả lời. Chẳng hạn, ở tám luồng trên A, thời gian trung bình này là 5,50 ms. Nhóm dùng số đo của từng yêu cầu để tính phần dư.

**Trang 6. Tại sao chọn 5 yêu cầu/giây mỗi luồng? Đây có phải tốc độ của một nhân viên không?**

Mỗi luồng là một kết nối TCP do bộ sinh tải điều khiển. Năm yêu cầu mỗi giây nghĩa là cứ 200 ms, máy khách gửi một yêu cầu theo lịch. Nhóm không giả định một người gõ năm câu hỏi mỗi giây.

Ở tám luồng, nếu mỗi luồng gửi 10 yêu cầu/giây thì tải phản hồi dự kiến là 41,94 Mbit/s trên một nhánh 25 Mbit/s. Lượt chạy thử A có nhiều yêu cầu hết hạn. Giảm nhịp xuống 5 đưa tải dự kiến về 20,97 Mbit/s. Nhóm vẫn khảo sát được nhánh bận và có đủ phản hồi để so sánh độ trễ giữa A và B. Có thể kiểm tra thêm bằng phép tính. Nếu đặt 6 yêu cầu/giây mỗi luồng, riêng dữ liệu phản hồi đã cần 25,17 Mbit/s, vượt 25 Mbit/s. Đây là giá trị dự kiến, nhóm không báo cáo một lượt đo ở mức 6. Nhóm chưa tối ưu nhịp gửi cho hệ thống thực tế.

**Trang 6 và 22. Tại sao có chỗ báo 512/1.360, có chỗ lại báo 0/2.400 yêu cầu thành công?**

Đây là hai lượt khác nhau, cùng thử A với tám luồng và 10 yêu cầu/giây mỗi luồng. Lượt dùng để chọn nhịp gửi ở trang 6 có 2 giây khởi động và 15 giây đo. Trong giai đoạn khởi động, 160 yêu cầu thành công. Trong thời gian đo, 352 yêu cầu thành công và 848 yêu cầu hết hạn. Cộng hai giai đoạn được 512/1.360.

Phép thử quá tải bổ sung ở trang 22 có 5 giây khởi động và 30 giây đo. Riêng trong 30 giây đo, A có 0/2.400 yêu cầu thành công. Cả hai lượt này đều nằm ngoài 24 lượt hợp lệ dùng để tính mức giảm P95 trong thí nghiệm chính.

**Trang 6. Ngân hàng có 3.000 nhân viên, vì sao nhóm chỉ thử đến tám luồng?**

Con số 3.000 mô tả quy mô nhân sự trong ví dụ mở đầu. Nhóm chưa có dữ liệu về số người cùng tra cứu hoặc tần suất sử dụng thực tế. Mục tiêu của thí nghiệm là đo tác động của cách phân luồng đến thời gian phản hồi trên một nhánh 25 Mbit/s. Để ước tính số người mà một ngân hàng có thể phục vụ, nhóm cần đo thêm nhu cầu thực tế của ngân hàng đó.

Mạng thử nghiệm chạy trên một máy ảo Ubuntu với Mininet và Open vSwitch. Hai máy khách c1 và c2, hai máy chủ giả lập a1 và a2, bốn switch, một gateway và một tường lửa tạo thành 10 nút. Mỗi luồng là một kết nối TCP. Ở tám luồng, mỗi máy khách mở bốn kết nối.

**Trang 6. Tại sao nhóm chọn 1, 2, 4 và 8 luồng mà không tăng từng luồng?**

Mỗi luồng tạo 5 × 65.536 × 8 = 2.621.440 bit/s theo chiều phản hồi. Khi giữ nguyên kích thước bản tin và nhịp gửi, tăng gấp đôi số luồng cũng làm tải dự kiến tăng gấp đôi. Chia tải phản hồi dự kiến cho 25 Mbit/s, nhóm được bốn mốc 10,5%, 21,0%, 41,9% và 83,9%.

Một luồng làm đối chứng vì chỉ c1 phát tải. Hai luồng là mức đầu tiên cả hai máy khách cùng gửi nên B có thể dùng cả hai nhánh. Bốn luồng cho thêm một điểm so sánh ở mức tải trung bình. Tám luồng đưa A đến gần giới hạn mà toàn bộ yêu cầu trong các lượt hợp lệ vẫn có phản hồi. Bước tiếp theo nếu tiếp tục nhân đôi sẽ cần 41,94 Mbit/s, vượt giới hạn 25 Mbit/s. Đây là phép tính dự kiến, nhóm không chạy 16 luồng trong thí nghiệm chính.

Bốn mốc giúp quan sát xu hướng trong phạm vi đã thử. Muốn xác định chính xác mức tải bắt đầu gây nghẽn, nhóm cần bổ sung các điểm đo gần vùng xuất hiện cảnh báo.

**Trang 6 và 13. Vì sao bảng dự kiến ghi 83,9% còn kết quả đo ghi 85,89%?**

Trang 6 tính từ kích thước phản hồi và nhịp gửi đã cấu hình. Ở tám luồng, tải phản hồi dự kiến là 20,97152 Mbit/s. Chia cho dung lượng nhánh 25 Mbit/s được 83,88608%, làm tròn thành 83,9%.

Trang 13 dùng bộ đếm byte ở cổng trên đường truyền, có tính phần đầu gói và có thể ghi nhận cả lưu lượng truyền lại. Nhóm tính mức sử dụng theo khoảng thời gian đo thực tế, rồi lấy trung bình ba lượt A ở tám luồng. Kết quả là 85,89%.

**Trang 6. Vì sao có 13.500 yêu cầu nhưng chỉ có 12 cặp so sánh?**

Mỗi luồng gửi 5 yêu cầu mỗi giây trong 30 giây đo, tức 150 yêu cầu. Bốn mức tải tương ứng với 150, 300, 600 và 1.200 yêu cầu mỗi lượt. Tổng của cả bốn mức là 2.250 yêu cầu. Lặp ba lần cho mỗi cấu hình được 6.750 yêu cầu. Hai cấu hình có tổng cộng 13.500 mã yêu cầu riêng biệt đã nhận đủ phản hồi.

Nhóm ghép hai lượt A và B cùng mức tải, cùng lần lặp thành một cặp. Bốn mức tải nhân ba lần lặp cho 12 cặp. Các yêu cầu trong cùng một lượt dùng chung tài nguyên mạng, nên 13.500 yêu cầu không tương đương 13.500 phép thử độc lập. Con số 13.500 chỉ tính trong 30 giây đo của 24 lượt hợp lệ, sau khi loại 4.500 yêu cầu ở giai đoạn khởi động.

**Trang 6. Nhóm tính 6.960 mẫu đo tải liên kết như thế nào?**

Trong mỗi lượt, NetLab ghi 30 mốc bộ đếm trên từng liên kết. Hai mốc kế tiếp cho một khoảng đo, nên mỗi liên kết có 29 khoảng. Một mẫu đo chứa số liệu cả hai chiều. Nhật ký có 29 khoảng nhân 10 liên kết nhân 24 lượt, tức 6.960 bản ghi. Nhóm đối chiếu chúng với số đo ứng dụng của cùng lượt để tìm liên kết cần kiểm tra trước.

**Trang 7. NetLab có tự đổi tuyến ngay khi phát hiện nghẽn không?**

NetLab tự thu thập số liệu trong lúc chạy và đánh giá sau lượt đo. Hệ thống có thể đề xuất cấu hình mới. Kỹ sư chọn Bỏ qua hoặc dừng tải rồi xác nhận để NetLab cài luật và kiểm tra kết nối. Cơ chế tự chuyển tuyến khi lưu lượng đang chạy mới là hướng nghiên cứu. Nhóm chưa triển khai trên mạng vận hành của doanh nghiệp.

**Trang 7 và 12. Phải chạy cả A và B rồi NetLab mới biết nên thử B hay không?**

Khi lượt A có đủ số liệu, NetLab đã có thể đánh giá các điều kiện để đề xuất B. Hai lượt A và B cùng tải dùng để kiểm tra sau đó xem mức cải thiện có thực sự xảy ra không. Trong nghiên cứu, nhóm còn chủ động thử B khi chưa có cảnh báo để xem việc chia tải ở mức thấp có tác dụng gì.

**Trang 7. Đóng góp của nhóm là gì khi đã có công cụ giám sát và cân bằng tải?**

Nhóm xây dựng được một quy trình mà kỹ sư có thể thao tác trên mạng thử nghiệm, từ tạo tải, xem lý do cảnh báo, quyết định thay đổi đến kiểm tra đường đi và so sánh lại. Nhóm đo được hiệu quả và giới hạn của cách chia tải cố định trong mô hình này. Nghiên cứu PLB là một tiền lệ về xử lý phân bố tải lệch. Nhóm không tuyên bố phát minh kỹ thuật cân bằng tải.

**Trang 7 và 18. Thành phần nào có quyền thay đổi mạng?**

*[Khi cần minh họa, mở [sơ đồ kiến trúc NetLab dự phòng](Du_phong/Kien_truc_NetLab.pdf).]*

Người vận hành gửi lựa chọn qua trình duyệt. Dịch vụ API tiếp nhận yêu cầu và chuyển cho tiến trình điều phối có quyền thao tác trên mạng. Sau khi tải dừng và người vận hành xác nhận, tiến trình này áp dụng cấu hình rồi kiểm tra lại. Nếu có lỗi, hệ thống thử khôi phục cấu hình cũ và xác minh lại. Nếu vẫn chưa xác định được trạng thái mạng, hệ thống chặn lượt mới để người vận hành kiểm tra.

### TV2 · Phương pháp đo

**Trang 8 và 12. Ảnh ghi 15 giây, vì sao phần thực nghiệm lại nói 30 giây?**

Cấu hình demo-f8 trên ảnh ngày 10/12 dùng 15 giây để minh họa thao tác. Các lượt matrix-final của thí nghiệm chính có 10 giây khởi động và 30 giây đo. Khi tổng hợp kết quả, nhóm chỉ ghép các lượt hợp lệ trong chính thí nghiệm đó. Ca NetLab từ chối ghép hai cấu hình tải khác nhau ở trang 12 là một kiểm tra riêng, tách biệt với hai lượt chạy lại trong nhật ký 26 lượt.

**Trang 9. Tại sao cho tám luồng gửi cùng lúc? Có phải người dùng thật cứ 200 ms lại cùng đặt câu hỏi không?**

Thưa cô, nhóm em đặt chung mốc hẹn gửi để tạo từng đợt yêu cầu có thể lặp lại trên A và B. Trong một lượt tám luồng có 150 mốc trong 30 giây đo. Ở mỗi mốc có tám yêu cầu theo lịch. Thời điểm thực sự gửi có thể lệch nhau, nên nhóm lưu cả thời điểm hẹn lẫn thời điểm phát thực tế.

Nhóm chưa có nhật ký ngân hàng để biết yêu cầu thường đến dồn hay rải đều. Để kiểm tra ảnh hưởng của giả định này, nhóm sẽ giữ 40 yêu cầu mỗi giây rồi so sánh lịch hiện tại với lịch gửi lệch pha giữa các luồng. Khi có dữ liệu thực, có thể phát lại các khoảng cách thời gian quan sát được.

**Trang 9–10. Vì sao tải trung bình 20,97 Mbit/s còn dưới 25 Mbit/s mà gói vẫn có thể phải chờ?**

Trung bình một giây không cho biết các gói đến cổng vào những thời điểm nào. Nếu nhiều phản hồi cùng đến trước khi cổng truyền xong đợt trước, các gói đến sau phải đợi. Ngay trong một đợt, các phản hồi cũng có thể phải chờ nhau.

Ở tám luồng, riêng dữ liệu của một đợt là 8 × 65.536 byte. Truyền số bit này qua một cổng 25 Mbit/s cần khoảng 167,8 ms nếu dùng toàn bộ dung lượng. Thời gian giữa hai mốc gửi là 200 ms. Phép tính minh họa khả năng dồn tải. Bộ đếm ghi nhận tổng cộng 446 gói rơi trên chặng từ Leaf 2 tới Spine 1 trong ba lượt A tám luồng.

**Trang 6 và 10. Nhóm tính 20,97 Mbit/s thế nào?**

Tám luồng, mỗi luồng 5 yêu cầu mỗi giây, tạo ra 40 phản hồi mỗi giây. Mỗi phản hồi có 65.536 byte. Nhân 40 với 65.536 và 8 bit mỗi byte, ta được 20.971.520 bit/s. Đây là tải ứng dụng theo lịch. Mức sử dụng liên kết lấy từ bộ đếm cổng, chia cho giới hạn băng thông HTB đã đặt.

**Trang 10. B có tự cân bằng tải theo tình trạng mạng không?**

B dùng luật OpenFlow tĩnh theo mạng con máy khách. c1 qua Spine 1 và c2 qua Spine 2 ở cả hai chiều. Nhóm không triển khai ECMP hay tự động đổi đường từng luồng. Cách gán cố định giúp nhóm biết trước lưu lượng nào sẽ chuyển và kiểm tra được đường đi sau khi đổi cấu hình.

**Trang 10. Vì sao nhóm theo dõi cổng ra ở Leaf 2?**

Hai đường từ máy chủ có tổng dung lượng 200 Mbit/s. Hai nhánh đi tiếp có tổng dung lượng 50 Mbit/s, tương ứng tỷ lệ 4 trên 1 tại Leaf 2. Với A, toàn bộ phản hồi chỉ dùng một nhánh 25 Mbit/s. Đây là lý do cần quan sát hàng đợi tại cổng đó. Để kết luận về từng lượt, nhóm vẫn phải đối chiếu với số đo thực tế.

**Trang 10. Một phản hồi mất bao lâu để truyền và vì sao P95 có thể vượt 168 ms?**

Riêng 64 KiB cần khoảng 21 ms để truyền qua một cổng 25 Mbit/s nếu dùng toàn bộ dung lượng. Với tám phản hồi trên một cổng, con số tương ứng là gần 168 ms. Khi B chia đều, bốn phản hồi trên mỗi cổng cần khoảng 84 ms. Các phép tính chỉ xét dữ liệu ứng dụng đi qua một cổng.

P95 đo trọn thời gian từ lúc máy khách gửi đến lúc nhận đủ phản hồi. Con số này còn chịu ảnh hưởng của quá trình xử lý, xếp hàng, các chặng khác và khả năng truyền lại. Vì vậy, 168 ms không phải giới hạn trên của P95.

**Trang 10. Hai nhánh của B đều là 10,49 Mbit/s. Vì sao cộng lại được 20,98 trong khi A chỉ có 20,97?**

Nhóm làm tròn từng ô riêng. Giá trị đầy đủ của mỗi nhánh ở tám luồng trên B là 10,48576 Mbit/s. Tổng hai nhánh là 20,97152 Mbit/s, đúng bằng tải dự kiến của A. Đây là tải ứng dụng theo lịch gửi. Các tỷ lệ đo ở cổng còn tính thêm phần đầu gói.

**Trang 11. Vì sao có thể trừ hai mốc thời gian ở hai máy khác nhau?**

Hai đầu trong NetLab là các tiến trình cùng chạy trên máy ảo Ubuntu. Chúng dùng chung đồng hồ đơn điệu của hệ điều hành nên nhóm có thể so sánh thời điểm ghi trong hai nhật ký. Với hai máy vật lý riêng, muốn dùng hiệu t₃ trừ t₂ để đo một chiều thì phải kiểm tra đồng bộ đồng hồ và sai số trước. Khoảng này vẫn gồm chi phí đóng gói và xử lý ở hai đầu.

**Trang 11. Có thể lấy P95 phản hồi trừ thời gian trung bình tại máy chủ không?**

Hai đại lượng này mô tả hai cách tổng hợp khác nhau. Nhóm ghép các mốc theo mã của từng yêu cầu, tính phần dư của từng yêu cầu trước rồi mới lấy trung bình. Mốc t₂ được ghi trước khi máy chủ đóng gói và gửi phản hồi, nên khoảng truyền ở tầng ứng dụng vẫn bao gồm một phần chi phí phần mềm.

**Trang 12. Quy tắc 95% có giống quy tắc trễ 100 ms không? Có phải NetLab luôn từ chối ngay khi một yêu cầu gửi muộn hơn 100 ms?**

Ở mức 5 yêu cầu/giây, mỗi luồng phải đạt ít nhất 4,75 yêu cầu/giây sau khởi động. Bộ sinh tải còn kiểm tra P95 của độ trễ phát so với nửa khoảng gửi. NetLab kiểm tra hai lượt hoàn thành, cùng cấu hình, cùng điều kiện mạng, đúng đường và tốc độ từng luồng tương ứng lệch không quá 10%.

Nhóm áp dụng thêm một tiêu chí chặt hơn cho bộ kết quả chính. Với một yêu cầu mỗi 200 ms trên mỗi luồng, chỉ cần một lần gửi muộn quá nửa khoảng đó, tức 100 ms, kể cả lúc khởi động, nhóm chạy lại lượt này. Mốc 100 ms áp dụng cho phát yêu cầu theo lịch. Thời gian người dùng chờ nhận phản hồi là đại lượng khác.

**Trang 12. Nhóm kiểm soát nhiễu từ máy ảo đến mức nào?**

Máy đo chính dùng Ubuntu 24.04.5 ARM64, 4 vCPU và 4 GiB RAM. Trong 30 giây đo, mỗi luồng dự kiến gửi 150 yêu cầu và phải đạt ít nhất 95% tốc độ mục tiêu. Nhóm đặt giới hạn trễ phát 100 mili giây cho từng yêu cầu, kể cả khi khởi động. Hai lượt không đạt được ghi lại trong nhật ký và chạy lại. Việc đảo thứ tự, lặp ba lần và dùng đối chứng một luồng giúp quan sát dao động còn lại.

### TV3 · Cảnh báo, khuyến nghị và quyền xác nhận

**Trang 13–14. Đang dùng P95, vì sao đến phần phát hiện nghẽn lại dùng P50?**

Thưa cô, hai chỉ số phục vụ hai câu hỏi khác nhau. P95 ở trang 13 được tính từ t₃ trừ t₀ của từng yêu cầu hoàn tất trong lượt. Chỉ số này cho biết mốc thời gian mà 95% yêu cầu đã hoàn tất. Khi xét chiều về, nhóm lấy P50 của t₃ trừ t₂ với các phản hồi đi qua liên kết đang bận trong cùng khoảng thời gian. Trung vị tăng cho thấy nhiều bản tin trong nhóm này bị chậm, ít bị chi phối bởi vài giá trị rất lớn.

Cách làm này có thể bỏ sót một số ít phản hồi rất chậm. P50 vẫn đo giữa hai đầu ứng dụng. Để xác định cổng nào cần kiểm tra trước, nhóm phải xem thêm bộ đếm tại từng cổng.

**Trang 14–15. Tại sao lấy 80%, gấp đôi và 90%? Có thể thay các mốc này không?**

Đây là các mốc nhóm chọn từ các lượt chạy thử, sau đó giữ nguyên khi phân tích bộ chính. Ở tám luồng, đỉnh tải của B khoảng 43–48%, còn A khoảng 88–98%. Mốc 80% nằm giữa hai vùng. Quy tắc ba cửa sổ liên tiếp giúp bỏ qua những đợt tăng rất ngắn.

Nhóm dùng hai lần mốc một luồng để nhận biết thời gian truyền tăng rõ so với lúc tải nhẹ. Chỉ riêng mức tăng đó chưa đủ để kết luận. Ở bốn luồng trên A, P50 chiều về khoảng 85 ms trong khi đỉnh tải chỉ khoảng 43%. Với goodput, nhóm quan sát mức thấp nhất khoảng 93% khi chưa quá tải, nên chọn ngưỡng dưới 90% và kiểm tra thêm số bản tin bị thiếu.

Nhiều bộ ngưỡng khác cũng có thể phù hợp. Để chọn tốt hơn, nhóm cần thử các ngưỡng khác nhau trên dữ liệu hiệu chỉnh, sau đó đánh giá báo sai và bỏ sót trên một tập độc lập có vị trí nghẽn đã biết.

**Trang 15. Vì sao có lúc goodput đạt 111%? Dữ liệu có tự tăng lên không?**

Một phản hồi thuộc yêu cầu hẹn gửi cuối khoảng trước có thể về đầu khoảng sau. NetLab đếm dữ liệu nhận được trong khoảng sau và so với lượng dự kiến theo lịch của chính khoảng đó. Tỷ lệ có thể vượt 100% trong khoảng ngắn. Khi cộng toàn bộ thời gian đo, nhóm vẫn kiểm tra từng mã yêu cầu và kích thước phản hồi.

Chẳng hạn, với tám luồng cùng đi qua một nhánh trên A, một đợt theo lịch có tám yêu cầu. Điều kiện nhận thiếu đòi hỏi thiếu hơn tám bản tin và goodput dưới 90% tải dự kiến trong khoảng đánh giá.

**Trang 14–15. Vì sao phải tách hai chiều và cần ít nhất 20 mẫu?**

Ở lượt hiệu chỉnh một luồng, nhóm đo 150 mẫu. Trung vị truyền yêu cầu 1 KiB là 2,52 mili giây, còn phản hồi 64 KiB là 23,86 mili giây. Dùng chung một mốc sẽ khiến phản hồi lớn dễ bị đánh giá sai. Ping đo thời gian khứ hồi nên không thể thay hai mốc này.

Hai mươi mẫu là mức tối thiểu nhóm đặt để hạn chế kết luận từ quá ít quan sát. Với độ trễ, nhóm xét bản tin gửi và nhận trọn trong khoảng đánh giá. Với goodput, nhóm xét số bản tin theo lịch. Nếu chưa có dấu hiệu xác nhận và còn thiếu mẫu hoặc mốc, hệ thống ghi thiếu dữ liệu. Nếu dữ liệu đầy đủ nhưng cả hai dấu hiệu đều chưa đạt, hệ thống chỉ ghi tải cao.

**Trang 16. Có phải nhóm đã chứng minh nghẽn chính xác tại Leaf 2?**

Nhóm khoanh vùng cổng cần kiểm tra trước. Hai chặng nối tiếp cùng mang các phản hồi chậm. Bộ đếm ghi 446 gói rơi trên chiều từ Leaf 2 tới Spine 1 và 0 ở chặng kế tiếp trong ba lượt A tám luồng. Vì thế cổng ra của Leaf 2 có bằng chứng bổ sung mạnh hơn. Nhóm chưa trực tiếp đo thời gian từng gói nằm trong hàng đợi để khẳng định toàn bộ phần chậm phát sinh tại đó.

**Trang 16. Có 12 đoạn cảnh báo thì có 12 điểm nghẽn không?**

Ba lượt A ở tám luồng tạo ra sáu đoạn cảnh báo trên mỗi chặng của đường về. Hai chặng nối tiếp cùng mang các phản hồi chậm nên có thể cùng báo. Bộ đếm gói rơi là bằng chứng bổ sung để ưu tiên kiểm tra cổng ra của Leaf 2.

**Trang 16. Có thể lấy 430 chia cho 446 để báo cáo độ chính xác không?**

Trong tổng số 446 gói rơi, có 430 gói rơi trong các đoạn cảnh báo. Các đoạn đó đã chiếm 84 trong 87 cửa sổ hợp lệ trên liên kết này. Tỷ lệ trên chỉ mô tả thời điểm gói rơi. Muốn đánh giá độ chính xác, nhóm cần tập dữ liệu có nhãn độc lập để đếm các trường hợp báo đúng, báo sai và bỏ sót.

**Trang 17. Vì sao liên kết máy khách có ngưỡng 20%?**

Trên liên kết máy khách 100 Mbit/s, 20% tương ứng 20 Mbit/s, bằng 80% dung lượng một nhánh 25 Mbit/s. Nhóm dùng ngưỡng này cùng giới hạn dưới 50% trên từng liên kết qua Spine 2 để sàng lọc trước khi đề xuất thử B. Sau khi chuyển, nhóm vẫn phải đo lại ở cùng mức tải.

**Trang 17. Nếu Spine 2 dưới 50% và mỗi máy khách dưới 20% thì chắc chắn chuyển xong sẽ không nghẽn chứ?**

Chưa thể bảo đảm. Mốc 50% giúp sàng lọc nhánh còn hơn nửa dung lượng khi quan sát A. Mốc 20% trên đường máy khách 100 Mbit/s giới hạn phần tải của mỗi máy dưới 20 Mbit/s. Nhóm kiểm tra hai điều kiện riêng, chưa dự báo chính xác tổng tải khi chúng trùng thời điểm.

Ví dụ giả định, trên cùng một chiều, Spine 2 đang mang 12 Mbit/s và c2 có thể chuyển thêm 15 Mbit/s. Hai giá trị riêng đều qua bước sàng lọc nhưng nếu trùng nhau, tổng 27 Mbit/s vượt dung lượng 25 Mbit/s. Vì thế NetLab chỉ đề xuất thử B. Kỹ sư vẫn phải xác nhận và đo lại.

**Trang 17. A chỉ đi qua Spine 1, vậy tải 63,21% trên Spine 2 từ đâu ra?**

Đây là ca kiểm tra riêng. Nhóm chủ động tạo thêm tải nền trên liên kết từ Leaf 1 tới Spine 2 để xem hệ thống có từ chối đề xuất B khi nhánh dự phòng bận hay không. Lưu lượng ứng dụng trên A vẫn đi qua Spine 1. Ca này nằm ngoài 12 cặp chính.

**Trang 18. Vì sao phải dừng tải dù kỹ sư đã xác nhận?**

Nếu đổi đường giữa một lượt, một phần bản tin đi theo cấu hình cũ và phần còn lại đi theo cấu hình mới. Khi đó khó quy số liệu của cả lượt cho một cấu hình. NetLab kiểm tra cả trạng thái lượt chạy lẫn xác nhận của người vận hành. Nếu kiểm tra sau khi áp dụng thất bại, hệ thống thử khôi phục luật cũ và kiểm tra lại.

### TV4 · Kiểm chứng và giới hạn

**Trang 19. Làm sao biết việc đổi đường thành công?**

Khi mạng rảnh, nhóm nhận đủ 480/480 phản hồi ICMP. Kết quả kiểm thử ghi nhận 33/33 ca hạ tầng và 4/4 ca giao thức đạt yêu cầu. Riêng việc đổi đường được xác nhận bằng bộ đếm OpenFlow và địa chỉ máy khách trong bản bắt gói. Mỗi điểm bắt dừng ở 2.500 gói hoặc sau 6 giây. Hai điểm cùng chạm giới hạn 2.500 chỉ cho biết cả hai đã thu đủ mẫu. Muốn so sánh tải phải xem bộ đếm liên kết.

**Trang 19–20. Cặp bắt gói và cặp trên giao diện có phải cùng hai lượt không?**

Đây là hai cặp riêng. Cặp ở trang 19 dùng địa chỉ của các gói TCP để kiểm chứng c1 và c2 thực sự đi qua nhánh nào. Cặp ngày 12/12 ở trang 20 minh họa thao tác từ màn hình Giám sát ở trang 7 tới màn hình So sánh. Khi trả lời câu hỏi nghiên cứu thứ ba, nhóm dùng 12 cặp của thí nghiệm chính ngày 10/12 ở trang 21.

**Trang 21. P95 đã giảm ở hai và bốn luồng, vậy NetLab có bỏ sót nghẽn không?**

Thưa cô, sáu cặp ở hai mức này đều có P95 thấp hơn khi dùng B. Tuy nhiên, có lợi khi chia tải và có nghẽn kéo dài là hai điều cần kiểm tra riêng. Với A ở hai và bốn luồng, mức sử dụng chưa đạt 80% trong ba khoảng liên tiếp.

Lịch gửi đồng thời có thể khiến các phản hồi phải đợi nhau trong từng đợt. Chia sang hai cổng có thể rút ngắn thời gian chờ này. Muốn kết luận có bỏ sót nghẽn hay không, nhóm cần đo thời gian xếp hàng và đối chiếu với dữ liệu độc lập. Một phép thử hữu ích là giữ nguyên số yêu cầu mỗi giây nhưng cho các luồng gửi lệch thời điểm.

**Trang 21. Mức giảm 51,75% có ổn định qua các lượt không?**

Ở tám luồng, mức giảm P95 của ba cặp lần lượt xấp xỉ 47,1%, 52,9% và 54,4%. Nhóm tính 51,75% từ chênh lệch giữa hai giá trị P95 trung bình, lấy A làm gốc. Mức sử dụng đỉnh trung bình giảm từ 92,99% xuống 43,64%. Với ba lần lặp, nhóm chỉ kết luận trong phạm vi đã thử.

Ở một luồng, chênh lệch tương đối lớn nhất theo trị tuyệt đối trong ba cặp là 10,83%. Mốc này mô tả dao động quan sát được khi cùng đường đi. Để ước lượng khoảng tin cậy, nhóm cần một thiết kế thống kê phù hợp.

**Trang 21. B có cải thiện tất cả các yêu cầu chậm không?**

Kết luận của nhóm áp dụng cho P95 và goodput. Ở hai luồng, P99 trung bình lại tăng từ 67,0 lên 82,3 mili giây và dao động giữa các lượt khá lớn. Vì vậy, nhóm chưa thể khẳng định tất cả các phân vị đều tốt hơn khi dùng B.

**Trang 20–22. Vì sao trên giao diện giảm 47,4% còn kết luận giảm 51,75%?**

Con số 47,4% thuộc một cặp kiểm chứng quy trình trên NetLab ngày 12/12, với P95 từ 184,8 xuống 97,2 mili giây. Kết luận 51,75% lấy từ ba cặp tám luồng của thí nghiệm chính ngày 10/12, với P95 trung bình từ 208,03 xuống 100,38 mili giây. Nhóm giữ hai bộ kết quả riêng.

**Trang 22. Nhóm chủ động giới hạn mỗi nhánh ở 25 Mbit/s thì kết quả có ý nghĩa gì với ngân hàng dùng đường 1 Gbit/s?**

Thưa cô, nhóm em dùng giới hạn này để tái hiện được tình huống phản hồi dồn vào một cổng trong khi nhánh khác còn rảnh. Điều có thể vận dụng là cách kiểm tra từng cổng, đối chiếu số đo ứng dụng, kiểm tra nhánh thay thế và đo lại sau khi đổi đường. Ở nơi chưa có bằng chứng về nghẽn, nhóm sẽ đo trước khi đề xuất chuyển.

Nếu giữ mức 20,97 Mbit/s và xét riêng tải phản hồi này trên một nhánh 1 Gbit/s, tỷ lệ chỉ khoảng 2,1%. Muốn có cùng tỷ lệ tải dự kiến 83,9% thì cần khoảng 839 Mbit/s. Đây là phép tính minh họa. Cùng tỷ lệ sử dụng vẫn có thể khác thời gian truyền và hàng đợi. Nhóm chưa thử ở 1 Gbit/s nên chưa thể dự báo mức giảm P95 cho ngân hàng.

Để kiểm chứng tiếp, nhóm cần biết tốc độ từng đường, tải nền và nhịp yêu cầu thực tế. Trên mạng thử nghiệm có đủ năng lực ở cả biên lẫn đường trục, nhóm sẽ thử nhiều mức băng thông và lịch gửi. Ở mỗi điều kiện, A và B phải dùng cùng tải.

**Trang 22. Nhóm đã tái hiện việc hết thời gian chờ trong tình huống ngân hàng chưa?**

Thí nghiệm chính ở 5 yêu cầu mỗi giây trên mỗi luồng tập trung vào thời gian chờ và goodput. Ở một phép thử bổ sung, nhóm tăng nhịp gửi lên 10 yêu cầu mỗi giây trên mỗi luồng. Lượt này độc lập với lần chạy thử ở trang 6. Ở tám luồng, tải dự kiến lên tới 41,94 Mbit/s, vượt giới hạn của một nhánh.

Trong 30 giây đo của phép thử bổ sung, A có 0/2.400 yêu cầu thành công và B có 2.400/2.400. Nếu tính cả 5 giây khởi động, A có 270/2.800 yêu cầu thành công. Mỗi tổ hợp bổ sung chỉ chạy một lần. Kết quả minh họa hiện tượng quá tải trong mô hình. Nhóm chưa có dữ liệu để kết luận nguyên nhân hết giờ ở một ngân hàng thực tế.

**Trang 22. Luật v3 đã được kiểm chứng độc lập chưa?**

Nhóm dùng v3 phân tích lại nhật ký đã thu với v2. Hai phiên bản ghi nhận cùng 12 đoạn cảnh báo trên tập này. Hai cặp A/B tái lập trên Ubuntu x86_64 giúp kiểm tra khả năng chạy lại quy trình. Để đánh giá độc lập luật v3, nhóm cần cố định các ngưỡng và thử trên dữ liệu mới có vị trí nghẽn đã biết.

### Ảnh gốc để mở khi cần phóng to

| Trang | Ảnh NetLab | Chi tiết cần chỉ |
|---|---|---|
| 7 | [Giám sát cấu hình A](assets/03-recommendation-a.png) | Chỉ hai dòng cảnh báo và dòng “Cân nhắc thử Profile B”. Ảnh đầy đủ có P95 là 184,8 ms ở bên dưới. |
| 8 | [Thiết lập tải](assets/02-luot-A.jpg) | Tám luồng, 5 yêu cầu/giây mỗi luồng và thời lượng minh họa 15 giây. |
| 12 | [Hai lượt khác cấu hình](assets/10-tu-choi-cap-khac-cau-hinh.jpg) và [cặp hợp lệ](assets/12-so-sanh-cap-chinh-thuc.jpg) | Ảnh trên báo “Hai lượt khác cấu hình tải”. Ảnh dưới báo “Cùng cấu hình và tải đầu vào”. |
| 18 | [Chặn Apply khi còn lượt chạy](assets/08-apply-during-run.png) và [kiểm tra xong B](assets/07-verify-b.png) | Ảnh trái có dòng từ chối màu đỏ. Hai vùng ảnh bên phải cho biết Profile B và trạng thái “verify · Hoàn tất”. |
| 20 | [Kết quả so sánh](assets/09-compare.png) | Đối chiếu cặp riêng ngày 12/12, dùng lại lượt A ở trang 7. |

### Tài liệu để tra số liệu

- **TV1** · [Nghiên cứu PLB, mục 2.1 và Hình 1](https://doi.org/10.1145/3544216.3544226), [phạm vi nguyên mẫu](../../Nhom18_De_cuong_chi_tiet.md) và [mô tả mạng](../../docs/network-handoff.md). Đối chiếu giới hạn từng chiều trong [bảng thông số mạng](../../docs/network-interface-contract.md) với [nhật ký kiểm tra của nhóm](../../evidence/qa/2026-12-10/verify-network/tc.json). Xem [cấu trúc bản tin](../../docs/workload-spec.md#L117), [khoảng chờ của máy chủ](../../workload/server.py#L97), [kế hoạch đo và kết quả chạy thử](../../docs/experiment-plan.md#L13) cùng [cấu hình chính](../../workload/configs/matrix-base.json). Tỷ lệ tại trang 6 tính từ số byte phản hồi theo lịch gửi. Mức sử dụng thực đo tại trang 13 lấy từ [bảng kết quả](../../results/matrix-final/aggregate.csv). Để kiểm tra lượt A đầu tiên ở 8 luồng trong [bảng 24 lượt](../../results/matrix-final/summary.csv), giải nén [gói dữ liệu gốc](../../results/raw/nhom18-matrix-final.tgz) rồi mở thư mục `nhom18-matrix-final/runs/r1-A-f8/`. Tệp `raw/requests.csv` ghi từng yêu cầu, còn `telemetry.json` ghi số đo liên kết. Có thể đối chiếu cả hai tệp với [danh sách mã SHA-256](../../results/raw/nhom18-matrix-final.files.sha256#L231-L257).
- **TV2** · [Lịch gửi từng luồng](../../workload/client.py#L95), [kiểm tra nhịp gửi](../../workload/client.py#L205), [điều kiện so sánh](../../measurement/tv3_provider.py#L137), [tiêu chí gửi muộn](../../scripts/run-matrix.py#L82), [nhật ký 26 lượt](../../results/matrix-final/attempts.csv), [24 lượt hợp lệ](../../results/matrix-final/summary.csv) và [số đo từng cặp](../../results/matrix-final/pairs.csv).
- **TV3** · [Thời gian truyền từng chiều](../../measurement/detect.py#L83), [điều kiện đề xuất B](../../measurement/detect.py#L170), [luật cảnh báo](../../docs/thresholds.md), [mốc một luồng](../../measurement/response_reference.json), [các đoạn cảnh báo](../../results/matrix-final/alerts.csv), [bảng tổng hợp](../../results/matrix-final/aggregate.csv), [ba ca kiểm tra đề xuất](../../evidence/qa/2026-12-12/pcap/report.json) và [điều kiện đổi tuyến](../../topology/runtime.py#L299).
- **TV4** · [Kết quả từng cặp](../../results/matrix-final/pairs.csv), [cặp riêng dùng để bắt gói](../../evidence/qa/2026-12-12/pcap/compare.json), [so sánh A/B](../../results/matrix-final/comparison.csv), [bản bắt gói và các ca biên](../../evidence/qa/2026-12-12/pcap/report.json), [kiểm chứng NetLab](../../evidence/qa/2026-12-12/netlab/browser-result.json), [hồ sơ kiểm thử](../../docs/qa-handoff.md) và [Chương 2 của báo cáo](../../Báo_cáo_HTMMT_nhóm_18/chuong2.tex).

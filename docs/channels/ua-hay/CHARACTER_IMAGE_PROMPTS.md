# Bộ prompt tạo ảnh nhân vật — ỦA, HAY! (bản nháp, chưa duyệt)

Mục đích: bạn tự tạo ảnh reference bằng công cụ tạo ảnh bạn chọn. Studio chỉ lưu và quản lý ảnh, **không** tự tạo ảnh cuối cùng. Mọi ảnh ở trạng thái **draft** cho đến khi bạn duyệt.

Các chi tiết ngoại hình lấy từ thiết kế đã thống nhất. Các chi tiết đánh dấu *(đề xuất)* là tôi tự chọn để prompt đủ cụ thể, bạn đổi tùy ý, nhưng **đổi một lần rồi giữ nguyên cho mọi ảnh**.

## 1. Cách giữ nhân vật nhất quán

1. Dùng **cùng một khối STYLE** (mục 2) cho mọi ảnh của mọi nhân vật.
2. Mỗi nhân vật dùng **cùng một khối CHARACTER** (mục 3), chép nguyên văn, không diễn đạt lại.
3. Tạo **character sheet trước** (front/side/back trên nền trơn). Chọn 1 ảnh tốt nhất làm ảnh gốc, các ảnh sau dùng nó làm ảnh tham chiếu nếu công cụ hỗ trợ (image reference / character reference).
4. Giữ cùng seed hoặc cùng cài đặt nếu công cụ cho phép.
5. Mỗi lần chỉ đổi **biểu cảm hoặc tư thế**, không đổi trang phục hay đặc điểm khác.
6. Nền trơn màu xám sáng hoặc trắng khi tạo reference, để sau này dễ ghép vào bối cảnh.

## 2. Khối STYLE (dùng chung)

```
stylized 3D cartoon comedy character, smooth clay-like materials, soft studio lighting, clean plain light-gray background, slightly exaggerated proportions, big expressive eyes, friendly modern Vietnamese young adult, high detail, consistent character design
```

## 3. Khối CHARACTER (mỗi nhân vật một khối)

**ua_hay_host — HOST (nam, 23–28 tuổi)**
```
young Vietnamese man around 25, slightly long face with a playful humorous look, short black slightly messy natural hair, medium height, balanced build, blue hoodie, dark navy blue jeans, colorful multi-color sneakers, no accessories, light warm skin tone
```

**ua_hay_male_01 — NAM 01**
```
young Vietnamese man, round face, slightly chubby body, short black slightly messy hair, expressive eyes, bright orange hoodie, simple dark pants (proposal), plain sneakers (proposal), light warm skin tone, naive and good-natured look
```

**ua_hay_male_02 — NAM 02**
```
young Vietnamese man, fit athletic build, short black hair, green bomber jacket over a white t-shirt, black pants, confident sly smirk, plain sneakers (proposal), light warm skin tone
```

**ua_hay_female_01 — NỮ 01**
```
young Vietnamese woman, sharp intelligent eyes, light purple jacket over a white top, dark blue jeans, white and purple sneakers, hair neatly tied or shoulder-length (proposal), light warm skin tone, confident and observant look
```

## 4. Các ảnh cần tạo cho mỗi nhân vật

| Ảnh | Prompt ghép | Tên file gợi ý |
|---|---|---|
| Character sheet (đủ người, trước/bên/sau) | `[STYLE] + [CHARACTER] + character turnaround sheet, front view, side view and back view, full body, neutral standing pose, same outfit in all views` | `<id>_sheet.png` |
| Chân dung chính diện | `[STYLE] + [CHARACTER] + close-up portrait, front view, neutral expression` | `<id>_face.png` |
| Biểu cảm (4 ảnh) | `[STYLE] + [CHARACTER] + close-up, expression: <happy / surprised / embarrassed / annoyed>` | `<id>_expr_<tên>.png` |

Ví dụ `<id>` = `ua_hay_male_01`.

**Mức tối thiểu để bắt đầu benchmark:** chỉ cần **1 ảnh toàn thân nhìn thẳng của ua_hay_male_01** trên nền trơn, tỷ lệ dọc 9:16 hoặc vuông, độ phân giải khoảng 1024 px cạnh dài. Các nhân vật khác tạo sau.

## 5. Negative prompt (dùng chung, nếu công cụ có ô negative)

```
different outfit, wrong clothing color, extra fingers, deformed hands, distorted face, realistic photo, text, watermark, logo, extra people, blurry, low quality, changed hairstyle
```

## 6. Nơi lưu ảnh

Lưu vào thư mục `workspace/ua-hay-refs/` trong dự án (thư mục này không được đưa lên git). Đặt tên theo bảng trên. Sau đó nhờ tôi nhập vào Studio với trạng thái draft.

## 7. Sau khi tạo xong

- Bạn **tự xem và duyệt** từng ảnh. Chỉ ảnh bạn duyệt mới được đánh dấu approved.
- Nếu đổi thiết kế sau khi đã duyệt, nhân vật sẽ tăng version và phải duyệt lại, vì mọi clip về sau tham chiếu đúng bản đã duyệt.

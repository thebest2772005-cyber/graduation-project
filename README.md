# AMR Mini – Firmware Tầng Thấp (STM32F407VET6)

Firmware điều khiển tầng thấp (Low-level Software) cho robot tự hành AMR vi sai 2 bánh, viết bằng C (STM32 HAL / Keil MDK-ARM) trên vi điều khiển **STM32F407VET6** (System Clock **168 MHz**).

---

## 1. Tính Năng Chính Của Firmware

1. **Đọc & xử lý cảm biến IMU MPU6050 (`Core/Src/MPU6050_normal.c`)**
   - Giao tiếp **I2C1** tốc độ cao **400 kHz** (`PB6/PB7`), bật nguồn cảm biến qua chân `MPU_Enable` (`PE1`).
   - Tự động kiểm tra kết nối `WHO_AM_I` (`0x68`) tối đa 10 lần khi khởi động; nếu lỗi sẽ phát còi cảnh báo (`BUZZER` – `PE2`).
   - **Tự động hiệu chuẩn Gyro khi khởi động (`MPU6050_CalibrateGyro`)**: Lấy trung bình **2.000 mẫu** để khử sai số tĩnh (`GyroOffsetX/Y/Z`) và phát **3 tiếng bíp còi** báo sẵn sàng (`Is_Calibrated = 1`).
   - **Lọc nhiễu & chống trôi góc (Anti-drift):**
     - Bộ lọc thông thấp IIR (`0.7 * prev + 0.3 * raw`) và vùng chết (`Deadzone`: `|g| < 0.15 °/s` $\rightarrow$ `0`).
     - **Auto-Bias động**: Khi robot đứng yên (`|gx|, |gy|, |gz| < 0.1 °/s` và gia tốc tổng nằm trong `0.99g – 1.01g`), tự động cập nhật độ lệch `gz_bias` (`0.999 * prev + 0.001 * gz`).
     - Thuật toán **Madgwick** với hệ số `beta` thích nghi (`0.05` khi đứng yên, `0.01` khi di chuyển) để ổn định góc `Roll`, `Pitch`, kết hợp tích phân vận tốc góc trục Z để xuất góc quay **`Robot_Yaw` liên tục** (không bị kẹt nhảy dấu ở $\pm 180^\circ$).

2. **Đọc Encoder hai bánh xe bằng phần cứng (`Core/Src/encoder.c`)**
   - Sử dụng bộ đếm **Hardware Encoder Mode (`TI12` – nhân 4x xung)** ở chu kỳ lấy mẫu `Ts = 10 ms` (`100 Hz`):
     - Bánh trái: **TIM2** (`PA0`, `PA1`)
     - Bánh phải: **TIM3** (`PA6`, `PA7`)
   - Thông số cơ khí (`Core/Inc/encoder.h`): Encoder `17 PPR`, hộp giảm tốc `50:1`, tổng xung đo thực tế `COUNTS_PER_REV = 814` xung/vòng trục bánh xe, bán kính bánh `WHEEL_RADIUS_M = 0.05 m` (`5 cm`).
   - Tính trực tiếp: tổng xung tích lũy, tốc độ vòng/phút (`RPM`), vận tốc góc (`rad/s`), vận tốc dài (`m/s`) và góc bánh xe (`0° – 360°`).

3. **Tính toán Odometry kết hợp Encoder + IMU (`Update_Odometry`)**
   - Chạy theo chu kỳ **10 ms (`100 Hz`)**:
     - Góc hướng $\theta$ lấy từ `Robot_Yaw` của MPU6050 (đổi sang radian và chuẩn hóa về $[-\pi, \pi]$).
     - Vận tốc dài robot: $v = \frac{v_{\text{left}} + v_{\text{right}}}{2}$.
     - Cập nhật tọa độ vị trí: $x += v \cos(\theta) \cdot T_s$, $y += v \sin(\theta) \cdot T_s$.

4. **Điều khiển động cơ vòng kín PI + Động học vi sai (`PI_vel`, `Set_Motor`)**
   - **Ngắt Timer 5 (`TIM5`)** tạo nhịp vòng điều khiển chuẩn **`10 ms` (`100 Hz`)**.
   - **Động học vi sai (`AMR_Teleop_Process`):** Với khoảng cách hai bánh `Base_Link = 0.31548 m` và bán kính bánh `0.05 m`, quy đổi lệnh $(v_x, \omega_z)$ từ tầng cao thành vận tốc góc mục tiêu `setpoint_L`, `setpoint_R` (`rad/s`) cho từng bánh.
   - **Bộ điều khiển PI độc lập 2 bánh kèm Anti-Windup (Back-Calculation):**
     - Bánh trái: `Kp_L = 560.0`, `Ki_L = 6000.0`, `Kb_L = Ki_L / Kp_L`
     - Bánh phải: `Kp_R = 470.0`, `Ki_R = 5000.0`, `Kb_R = Ki_R / Kp_R`
     - Tự động ngắt xung và reset tích phân khi `|setpoint| <= 0.05 rad/s` để tránh ù/giật motor khi đứng yên.
     - *(Ngoài ra có sẵn module PID tổng quát kèm khâu D lọc thông thấp tại `Core/Src/pid_controller.c` & `Core/Inc/pid_controller.h` để mở rộng tuning).*
   - **Xuất xung PWM 1 kHz điều khiển cầu H (`ARR_MAX = 20999`, `ARR_MIN = 10`):**
     - Bánh trái: **TIM8** `CH3/CH4` (`PC8`, `PC9`)
     - Bánh phải: **TIM4** `CH3/CH4` (`PD14`, `PD15`)

5. **Giao tiếp UART1 DMA hai chiều với Raspberry Pi / ROS 2 (`115200 bps`, 8N1)**
   - **Nhận lệnh vận tốc (`cmd_vel`) qua DMA (`HAL_UARTEx_ReceiveToIdle_DMA`):**
     - Gói tin **10 byte**: `[0xAA]` + `float linear_x` (4 byte, little-endian) + `float angular_z` (4 byte, little-endian) + `[0x0D]`.
     - **An toàn mất kết nối (UART Timeout Watchdog):** Nếu quá **200 ms** không nhận được gói tin hợp lệ từ Pi, firmware tự động đưa `linear_x = 0`, `angular_z = 0` để dừng robot an toàn.
   - **Truyền Odometry lên Pi (`UART1_Send_Odom`) ở tần số `50 Hz` (`20 ms`/lần):**
     - Gói tin **14 byte**: `[0xAA]` + `float x` (4 byte) + `float y` (4 byte) + `float theta` (4 byte) + `[0x0D]`.

---

## 2. Sơ Đồ Chân Kết Nối (Pinout)

| Ngoại vi / Chức năng | Timer / Giao tiếp | Chân STM32F407 | Ghi chú |
| :--- | :--- | :--- | :--- |
| **Encoder Bánh Trái** | `TIM2` (CH1, CH2) | `PA0`, `PA1` | `ENC1_A`, `ENC1_B` |
| **Encoder Bánh Phải** | `TIM3` (CH1, CH2) | `PA6`, `PA7` | `ENC2_A`, `ENC2_B` |
| **PWM Động Cơ Trái** | `TIM8` (CH3, CH4) | `PC8`, `PC9` | `P_5`, `P_6` (điều khiển 2 chiều) |
| **PWM Động Cơ Phải** | `TIM4` (CH3, CH4) | `PD14`, `PD15` | `P_3`, `P_4` (điều khiển 2 chiều) |
| **IMU MPU6050** | `I2C1` (400 kHz) | `PB6` (SCL), `PB7` (SDA) | `PE1`: Enable (mức thấp), `PE0`: `EXTI0` |
| **Giao tiếp ROS 2 (Pi)** | `USART1` (DMA RX) | TX/RX mặc định `USART1` | Baudrate `115200`, 8N1 |
| **Còi & LED báo** | GPIO Output | `PE2` (`BUZZER`), `PA2` (`LED`) | Bíp 3 tiếng sau khi Calibrate IMU xong |

---

## 3. Cấu Trúc Thư Mục Mã Nguồn Chính

```text
├── Firmware.ioc                 # Cấu hình ngoại vi & clock STM32CubeMX (STM32F407VETx)
├── Core/
│   ├── Inc/
│   │   ├── main.h               # Định nghĩa chân GPIO & prototype hệ thống
│   │   ├── encoder.h            # Thông số cơ khí bánh xe, tỷ số truyền, xung/vòng
│   │   ├── pid_controller.h     # Khai báo bộ PID Anti-Windup + lọc khâu D
│   │   └── MPU6050_normal.h     # Định nghĩa thanh ghi MPU6050 & bộ lọc Madgwick
│   └── Src/
│       ├── main.c               # Vòng lặp 10ms, PI vận tốc, Odometry, UART1 DMA
│       ├── encoder.c            # Tính xung, RPM, rad/s, m/s từ Timer Encoder
│       ├── pid_controller.c     # Thuật toán PID có Anti-Windup & Low-Pass Filter
│       └── MPU6050_normal.c     # Driver MPU6050 I2C, Calibrate, Auto-Bias & Madgwick
└── MDK-ARM/
    └── Firmware.uvprojx         # Project Keil uVision 5
```

---

## 4. Lưu Ý Khi Khởi Động Robot

- Khi mới cấp nguồn hoặc nhấn Reset trên board STM32, **đặt robot đứng yên hoàn toàn trên mặt phẳng trong ~1–2 giây đầu** để firmware lấy 2.000 mẫu bù Offset Gyro cho MPU6050.
- Sau khi nghe thấy **3 tiếng bíp từ còi (`BUZZER`)**, hệ thống đã hoàn tất hiệu chuẩn và sẵn sàng nhận lệnh từ tầng cao (Raspberry Pi / ROS 2).

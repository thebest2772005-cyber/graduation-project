# AMR Robot – Hướng Dẫn Vận Hành (ROS 2 Humble / Docker)

Tài liệu hướng dẫn từng bước từ lúc truy cập vào Raspberry Pi, khởi chạy Docker, vẽ bản đồ (**Mapping**) cho tới chạy tự hành (**Nav2**).

> **Cấu trúc workspace:**
> - Trên Ubuntu (Raspberry Pi): `~/high_software/amr_ws`
> - Bên trong Docker `ros2_humble`: `/root/ros2_ws` *(bind-mount trực tiếp 2 chiều với `~/high_software/amr_ws`)*

---

## 0. Truy Cập Raspberry Pi & Khởi Động Docker

### Bước 0.1: Truy cập vào Raspberry Pi (từ máy tính/laptop cùng mạng Wi-Fi/LAN)
```bash
ssh kristo@192.168.2.172
# hoặc theo hostname:
ssh kristo@kristo-desktop
```
*(Nếu đổi mạng Wi-Fi, kiểm tra lại IP của Pi bằng lệnh `hostname -I` trên Pi).*

### Bước 0.2: Khởi động (Start) container Docker
Nếu Pi vừa mới bật lại nguồn, chạy lệnh sau để bật container `ros2_humble`:
```bash
docker start ros2_humble
```
Kiểm tra container đã lên (`Up`):
```bash
docker ps
```

### Bước 0.3: Vào bên trong Docker
Mỗi khi cần mở một terminal mới để chạy ROS 2 trên robot, chạy lệnh:
```bash
docker exec -it ros2_humble bash
```
*(Bên trong container, `/root/.bashrc` đã tự động `source /opt/ros/humble/setup.bash`, `source /root/ros2_ws/install/setup.bash` và tự tạo symlink USB `/dev/rplidar`, `/dev/stm32`).*

Kiểm tra nhanh cổng USB LiDAR và STM32 trước khi chạy:
```bash
ls -la /dev/ttyUSB* /dev/rplidar /dev/stm32
```
- `/dev/rplidar` $\rightarrow$ `/dev/ttyUSB0` (RPLidar)
- `/dev/stm32` $\rightarrow$ `/dev/ttyUSB1` (STM32 Odom & Motor)

**Nếu tên cổng `/dev/ttyUSB*` bị đổi (hoặc muốn chuyển sang dùng symlink cố định `/dev/rplidar`, `/dev/stm32`), sửa tại 2 file sau:**
- **Cổng RPLidar (`serial_port` – dòng 8):**
  - Trên Pi: `~/high_software/amr_ws/src/lab_bot/config/rplidar.yaml`
  - Trong Docker: `/root/ros2_ws/src/lab_bot/config/rplidar.yaml`
- **Cổng STM32 (`port` của `odom_receiver.py` – dòng 95):**
  - Trên Pi: `~/high_software/amr_ws/src/lab_bot/launch/bringup.launch.py`
  - Trong Docker: `/root/ros2_ws/src/lab_bot/launch/bringup.launch.py`
  *(Nếu chạy riêng file `Lidar.launch.py`, tham số mặc định là `/dev/rplidar` tại dòng 17 của `amr_ws/src/lab_bot/launch/Lidar.launch.py`).*

*(Nếu vừa sửa code hoặc file launch/config cần build lại):*
```bash
cd /root/ros2_ws
colcon build --symlink-install --packages-select lab_bot
source install/setup.bash
```

---

## 1. Chạy Mapping (Vẽ Bản Đồ SLAM)

### 1.1. Launch phần cứng robot (Terminal 1 – trong Docker)
Mở terminal vào Docker và khởi chạy driver STM32, Odom, RPLidar, bộ lọc tia scan và TF robot:
```bash
docker exec -it ros2_humble bash
ros2 launch lab_bot bringup.launch.py
```
Kiểm tra nhanh (nếu cần): thấy log `odom: ... frames` và không báo lỗi `SL_RESULT_OPERATION_TIMEOUT` là phần cứng đã sẵn sàng.

---

### 1.2. Setup & mở RViz2 (trên Laptop / PC cùng mạng với Pi)
> **Lưu ý:** Docker `ros2_humble` chạy với `--net=host` và `ROS_DOMAIN_ID=0`. Máy tính/laptop cần dùng cùng `ROS_DOMAIN_ID=0` và kết nối cùng mạng với Raspberry Pi.

Mở RViz2 bằng file cấu hình có sẵn:
```bash
rviz2 -d ~/high_software/amr_ws/src/lab_bot/rviz/robot.rviz
```
*(Hoặc nếu chạy từ máy tính cá nhân chưa có sẵn đường dẫn trên, mở `rviz2` và thiết lập theo các mục sau):*
1. **Global Options $\rightarrow$ Fixed Frame:** chọn `map` *(hoặc tạm chọn `odom` trước khi bật node mapping)*.
2. Nhấn nút **Add** (góc dưới bên trái) $\rightarrow$ thêm lần lượt:
   - **RobotModel** $\rightarrow$ `Description Topic`: `/robot_description` *(hiển thị mô hình 3D xe)*
   - **TF** *(hiển thị hệ tọa độ `map -> odom -> base_footprint -> base_link -> lidar_link`)*
   - **LaserScan** $\rightarrow$ `Topic`: `/scan_filtered` *(chỉnh Style = `Points`, Size = `0.03` để nhìn rõ tia quét)*
   - **Map** $\rightarrow$ `Topic`: `/map` *(hiển thị bản đồ đang vẽ)*
3. *(Tùy chọn)* Thêm bảng lưu map trên RViz: **Panels $\rightarrow$ Add New Panel $\rightarrow$ `SlamToolboxPlugin`**.

---

### 1.3. Chạy Mapping & lái robot quét bản đồ
#### Bật node SLAM Toolbox (Terminal 2 – trong Docker)
```bash
docker exec -it ros2_humble bash
ros2 launch lab_bot mapping.launch.py
```
*(File [`mapping.launch.py`](amr_ws/src/lab_bot/launch/mapping.launch.py) chạy `async_slam_toolbox_node` sử dụng topic `/scan_filtered`).*

#### Điều khiển robot di chuyển bằng bàn phím (Terminal 3 – trong Docker)
```bash
docker exec -it ros2_humble bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```
* Lái xe đi chậm rãi (`i`, `j`, `l`, `,`, giảm tốc bằng `z`/`x`) quét hết các góc tường; tránh xoay quá nhanh để hạn chế trượt/nhòe bản đồ.

#### Lưu bản đồ sau khi quét xong (Terminal 4 – trong Docker)
```bash
docker exec -it ros2_humble bash
ros2 run nav2_map_server map_saver_cli -f /root/ros2_ws/src/lab_bot/maps/my_map
```
Lệnh sẽ lưu ra 2 file `my_map.yaml` và `my_map.pgm` trong `amr_ws/src/lab_bot/maps/`.
> Nếu muốn Nav2 chạy bằng bản đồ vừa lưu, sửa tên file ở biến `map_file` trong [`amr_ws/src/lab_bot/launch/nav_rl.launch.py`](amr_ws/src/lab_bot/launch/nav_rl.launch.py) (mặc định đang dùng `NewLidar_edited.yaml`).

---

## 2. Chạy Nav2 (Tự Hành Dẫn Đường)

### 2.1. Launch phần cứng robot (Terminal 1 – trong Docker)
```bash
docker exec -it ros2_humble bash
ros2 launch lab_bot bringup.launch.py
```

---

### 2.2. Chạy hệ thống Nav2 (Terminal 2 – trong Docker)
```bash
docker exec -it ros2_humble bash
ros2 launch lab_bot nav_rl.launch.py
```
> File [`nav_rl.launch.py`](amr_ws/src/lab_bot/launch/nav_rl.launch.py) sẽ tự động:
> 1. Đồng bộ thông số vận tốc & gia tốc từ `FollowPath` (DWB) sang `velocity_smoother` trong [`lab_params.yaml`](amr_ws/src/lab_bot/config/lab_params.yaml).
> 2. Nạp bản đồ mặc định (`NewLidar_edited.yaml`).
> 3. Khởi chạy đầy đủ các node Nav2 (`map_server`, `amcl`, `controller_server`, `planner_server`, `bt_navigator`, `behavior_server`, `velocity_smoother`).

---

### 2.3. Mở RViz2 & thao tác chạy tự hành (trên Laptop / PC)
Mở RViz2:
```bash
rviz2 -d ~/high_software/amr_ws/src/lab_bot/rviz/robot.rviz
```
**Các bước cho robot chạy:**
1. **Định vị ban đầu (`2D Pose Estimate`):**
   - Chọn công cụ **2D Pose Estimate** trên thanh công cụ trên cùng của RViz2.
   - Click đúng vị trí xe đang đứng thực tế trên bản đồ và **kéo theo hướng mũi xe**.
   - Quan sát thấy dải điểm tia LiDAR (`/scan_filtered`) khớp trùng với tường trên bản đồ là đạt.
2. **Thả điểm đích (`Nav2 Goal`):**
   - Chọn **Nav2 Goal** (hoặc **2D Goal Pose**), click vào điểm đích trên bản đồ và kéo hướng muốn đỗ.
   - Robot sẽ tự vạch đường đi (`/plan`) và di chuyển tránh vật cản tới đích.

---

## 3. Lệnh Kiểm Tra & Hỗ Trợ Nhanh

* **Kiểm tra dữ liệu cảm biến & điều khiển (trong Docker):**
  ```bash
  ros2 topic hz /scan_filtered     # Kiểm tra tần số LiDAR sau lọc (~10 Hz)
  ros2 topic echo /odom            # Kiểm tra dữ liệu Odometry từ STM32
  ros2 topic echo /cmd_vel         # Kiểm tra lệnh vận tốc gửi xuống motor
  ```
* **Tự động đồng bộ thông số tốc độ khi bấm `Ctrl + S` chỉnh `lab_params.yaml` (trên Pi):**
  ```bash
  python3 ~/high_software/amr_ws/src/lab_bot/scripts/sync_params.py --watch
  ```
* **Nếu gặp lỗi `SL_RESULT_OPERATION_TIMEOUT` từ RPLidar:**
  - Rút cáp USB của RPLidar ra cắm lại chắc chắn, kiểm tra mô-tơ LiDAR có quay không rồi chạy lại `bringup.launch.py`.

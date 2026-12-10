#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
import math

class LaserScanFilter180(Node):
    def __init__(self):
        super().__init__('laser_scan_filter_180')

        # ==========================================================
        # CHỌN 1 TRONG 4 HƯỚNG BẠN MUỐN LẤY 180 ĐỘ:
        # 'FRONT' : Nửa trên (chính diện mũi xe)
        # 'REAR'  : Nửa dưới (phía sau đuôi xe)
        # 'LEFT'  : Nửa bên trái
        # 'RIGHT' : Nửa bên phải
        # ==========================================================
        self.DIRECTION = 'REAR'

        self.subscription = self.create_subscription(
            LaserScan,
            '/scan',
            self.scan_callback,
            10
        )
        self.publisher = self.create_publisher(LaserScan, '/scan_filtered', 10)
        self.get_logger().info(f'Laser Scan Filter 180 đang chọn hướng: {self.DIRECTION}')

    def scan_callback(self, msg: LaserScan):
        total_pts = len(msg.ranges)
        if total_pts == 0:
            return

        filtered_msg = LaserScan()
        filtered_msg.header = msg.header
        filtered_msg.time_increment = msg.time_increment
        filtered_msg.scan_time = msg.scan_time
        filtered_msg.range_min = msg.range_min
        filtered_msg.range_max = msg.range_max
        filtered_msg.angle_increment = msg.angle_increment
        filtered_msg.angle_min = msg.angle_min
        filtered_msg.angle_max = msg.angle_max

        ranges = list(msg.ranges)
        intensities = list(msg.intensities) if msg.intensities else []

        quarter = total_pts // 4
        half = total_pts // 2

        # Thay vì cắt ngắn mảng (làm lệch kích thước và góc khiến SLAM Toolbox drop scan),
        # ta giữ nguyên toàn bộ mảng và gán góc bị che thành vô cực (inf)
        if self.DIRECTION == 'FRONT':
            # Giữ nửa trước, gán nửa sau thành inf
            for i in range(0, quarter):
                ranges[i] = float('inf')
                if intensities: intensities[i] = 0.0
            for i in range(quarter + half, total_pts):
                ranges[i] = float('inf')
                if intensities: intensities[i] = 0.0

        elif self.DIRECTION == 'REAR':
            # Giữ nửa sau, gán nửa trước thành inf
            for i in range(quarter, quarter + half):
                ranges[i] = float('inf')
                if intensities: intensities[i] = 0.0

        elif self.DIRECTION == 'LEFT':
            # Giữ nửa trái, gán nửa phải thành inf
            for i in range(0, half):
                ranges[i] = float('inf')
                if intensities: intensities[i] = 0.0

        elif self.DIRECTION == 'RIGHT':
            # Giữ nửa phải, gán nửa trái thành inf
            for i in range(half, total_pts):
                ranges[i] = float('inf')
                if intensities: intensities[i] = 0.0

        else:
            self.get_logger().error(f'Hướng không hợp lệ: {self.DIRECTION}')
            return

        filtered_msg.ranges = ranges
        filtered_msg.intensities = intensities

        self.publisher.publish(filtered_msg)


def main(args=None):
    rclpy.init(args=args)
    node = LaserScanFilter180()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
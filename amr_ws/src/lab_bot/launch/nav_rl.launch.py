import os
import re

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def sync_velocity_smoother(yaml_path):
    """
    Tự động đọc thông số vận tốc & gia tốc từ FollowPath (controller_server)
    và đồng bộ vào velocity_smoother để người dùng chỉ cần sửa ở FollowPath.
    """
    target_path = os.path.realpath(yaml_path)
    if not os.path.exists(target_path):
        return

    try:
        with open(target_path, 'r', encoding='utf-8') as f:
            content = f.read()

        cs_idx = content.find('controller_server:')
        vs_idx = content.find('velocity_smoother:')
        if cs_idx == -1 or vs_idx == -1:
            return

        follow_path_text = content[cs_idx:vs_idx]
        vx_m = re.search(r'max_vel_x:\s*([0-9.]+)', follow_path_text)
        vth_m = re.search(r'max_vel_theta:\s*([0-9.]+)', follow_path_text)
        ax_m = re.search(r'acc_lim_x:\s*([0-9.]+)', follow_path_text)
        ath_m = re.search(r'acc_lim_theta:\s*([0-9.]+)', follow_path_text)
        dx_m = re.search(r'decel_lim_x:\s*(-?[0-9.]+)', follow_path_text)
        dth_m = re.search(r'decel_lim_theta:\s*(-?[0-9.]+)', follow_path_text)

        if not all([vx_m, vth_m, ax_m, ath_m, dx_m, dth_m]):
            return

        vx = float(vx_m.group(1))
        vth = float(vth_m.group(1))
        ax = float(ax_m.group(1))
        ath = float(ath_m.group(1))
        dx = -abs(float(dx_m.group(1)))
        dth = -abs(float(dth_m.group(1)))

        changed = False

        # Tự động đồng bộ max_speed_xy = max_vel_x trong FollowPath (tránh quên)
        speed_xy_m = re.search(r'max_speed_xy:\s*([0-9.]+)', follow_path_text)
        if speed_xy_m and float(speed_xy_m.group(1)) != vx:
            follow_path_text = re.sub(r'(max_speed_xy:\s*)[0-9.]+', rf'\g<1>{vx}', follow_path_text)
            content = content[:cs_idx] + follow_path_text + content[vs_idx:]
            vs_idx = content.find('velocity_smoother:')
            changed = True

        vs_content = content[vs_idx:]

        def extract_floats(pattern, text):
            m = re.search(pattern, text)
            return [float(x) for x in re.findall(r'[-+]?[0-9]*\.?[0-9]+', m.group(1))] if m else []

        cur_max_vel = extract_floats(r'max_velocity:\s*(\[[^\]]*\])', vs_content)
        cur_min_vel = extract_floats(r'min_velocity:\s*(\[[^\]]*\])', vs_content)
        cur_max_acc = extract_floats(r'max_accel:\s*(\[[^\]]*\])', vs_content)
        cur_max_dec = extract_floats(r'max_decel:\s*(\[[^\]]*\])', vs_content)

        target_max_vel = [vx, 0.0, vth]
        target_min_vel = [0.0, 0.0, -vth]
        target_max_acc = [ax, 0.0, ath]
        target_max_dec = [dx, 0.0, dth]

        if (cur_max_vel != target_max_vel or
            cur_min_vel != target_min_vel or
            cur_max_acc != target_max_acc or
            cur_max_dec != target_max_dec):

            new_vs_content = re.sub(r'(max_velocity:\s*)\[[^\]]*\]', rf'\g<1>[{vx}, 0.0, {vth}]', vs_content)
            new_vs_content = re.sub(r'(min_velocity:\s*)\[[^\]]*\]', rf'\g<1>[0.0, 0.0, {-vth}]', new_vs_content)
            new_vs_content = re.sub(r'(max_accel:\s*)\[[^\]]*\]', rf'\g<1>[{ax}, 0.0, {ath}]', new_vs_content)
            new_vs_content = re.sub(r'(max_decel:\s*)\[[^\]]*\]', rf'\g<1>[{dx}, 0.0, {dth}]', new_vs_content)

            content = content[:vs_idx] + new_vs_content
            changed = True

        if changed:
            with open(target_path, 'w', encoding='utf-8') as f:
                f.write(content)

            print(f"\033[92m[nav_rl.launch] 🔄 ĐÃ TỰ ĐỘNG NẠP THÔNG SỐ TỪ DWB SANG SMOOTHER:\033[0m")
            print(f"  - max_velocity: [{vx}, 0.0, {vth}]")
            print(f"  - min_velocity: [0.0, 0.0, {-vth}]")
            print(f"  - max_accel:    [{ax}, 0.0, {ath}]")
            print(f"  - max_decel:    [{dx}, 0.0, {dth}]")
    except Exception as e:
        print(f"[nav_rl.launch] Cảnh báo lỗi đồng bộ params: {e}")


def generate_launch_description():

    robot_pkg = get_package_share_directory('lab_bot')
    nav2_bringup_pkg = get_package_share_directory('nav2_bringup')

    nav2_params_file = os.path.join(
        robot_pkg,
        'config',
        'lab_params.yaml'
    )

    # Tự động đồng bộ velocity_smoother từ FollowPath
    sync_velocity_smoother(nav2_params_file)

    map_file = os.path.join(
        robot_pkg,
        'maps',
        'NewLidar_edited.yaml'
    )

    use_sim_time = LaunchConfiguration('use_sim_time')

    declare_use_sim_time = DeclareLaunchArgument(
        'use_sim_time',
        default_value='false',
        description='Use simulation (Gazebo) clock if true'
    )

    nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                nav2_bringup_pkg,
                'launch',
                'bringup_launch.py'
            )
        ),
        launch_arguments={
            'use_sim_time': use_sim_time,
            'params_file': nav2_params_file,
            'map': map_file,
            'autostart': 'true',
            'use_composition': 'False'
        }.items()
    )

    return LaunchDescription([
        declare_use_sim_time,
        nav2,
    ])
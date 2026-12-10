#!/usr/bin/env python3
"""
Script tự động đồng bộ thông số tốc độ/gia tốc từ FollowPath (DWB)
xuống velocity_smoother trong lab_params.yaml.

Sử dụng:
  - Đồng bộ 1 lần:   python3 sync_params.py
  - Tự động theo dõi khi bạn lưu file (Ctrl+S): python3 sync_params.py --watch
"""

import os
import sys
import time
import re

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Tự động tìm đường dẫn file lab_params.yaml
try:
    from ament_index_python.packages import get_package_share_directory
    pkg_share = get_package_share_directory('lab_bot')
    candidate = os.path.join(pkg_share, 'config', 'lab_params.yaml')
    DEFAULT_YAML = os.path.realpath(candidate) if os.path.exists(candidate) else os.path.realpath(os.path.join(SCRIPT_DIR, '..', 'config', 'lab_params.yaml'))
except Exception:
    DEFAULT_YAML = os.path.realpath(os.path.join(SCRIPT_DIR, '..', 'config', 'lab_params.yaml'))


def sync_params(yaml_path=DEFAULT_YAML, verbose=True):
    target_path = os.path.realpath(yaml_path)
    if not os.path.exists(target_path):
        if verbose:
            print(f"[LỖI] Không tìm thấy file: {target_path}")
        return False

    try:
        with open(target_path, 'r', encoding='utf-8') as f:
            content = f.read()

        cs_idx = content.find('controller_server:')
        vs_idx = content.find('velocity_smoother:')
        if cs_idx == -1 or vs_idx == -1:
            if verbose:
                print("[CẢNH BÁO] Không tìm thấy controller_server hoặc velocity_smoother trong file.")
            return False

        follow_path_text = content[cs_idx:vs_idx]
        vx_m = re.search(r'max_vel_x:\s*([0-9.]+)', follow_path_text)
        vth_m = re.search(r'max_vel_theta:\s*([0-9.]+)', follow_path_text)
        ax_m = re.search(r'acc_lim_x:\s*([0-9.]+)', follow_path_text)
        ath_m = re.search(r'acc_lim_theta:\s*([0-9.]+)', follow_path_text)
        dx_m = re.search(r'decel_lim_x:\s*(-?[0-9.]+)', follow_path_text)
        dth_m = re.search(r'decel_lim_theta:\s*(-?[0-9.]+)', follow_path_text)

        if not all([vx_m, vth_m, ax_m, ath_m, dx_m, dth_m]):
            if verbose:
                print("[CẢNH BÁO] Không đủ trường thông số trong FollowPath.")
            return False

        vx = float(vx_m.group(1))
        vth = float(vth_m.group(1))
        ax = float(ax_m.group(1))
        ath = float(ath_m.group(1))
        dx = -abs(float(dx_m.group(1)))
        dth = -abs(float(dth_m.group(1)))

        changed = False

        # Tự động đồng bộ max_speed_xy = max_vel_x trong FollowPath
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

            print(f"\033[92m[Auto-Sync] ĐÃ CẬP NHẬT THÀNH CÔNG velocity_smoother:\033[0m")
            print(f"  - max_velocity: [{vx}, 0.0, {vth}]")
            print(f"  - min_velocity: [0.0, 0.0, {-vth}]")
            print(f"  - max_accel:    [{ax}, 0.0, {ath}]")
            print(f"  - max_decel:    [{dx}, 0.0, {dth}]")
            return True
        else:
            if verbose:
                print(f"[Auto-Sync] velocity_smoother đã đồng bộ chuẩn với FollowPath (Không cần sửa).")
                print(f"  - max_velocity: {cur_max_vel}")
                print(f"  - max_accel:    {cur_max_acc}")
                print(f"  - max_decel:    {cur_max_dec}")
            return False

    except Exception as e:
        print(f"[LỖI] Không thể đồng bộ: {e}")
        return False


def watch_file(yaml_path=DEFAULT_YAML):
    target_path = os.path.realpath(yaml_path)
    print(f"\033[96m[Watcher] Đang theo dõi file: {target_path}\033[0m")
    print("\033[93m-> Mỗi khi bạn sửa FollowPath và bấm Ctrl+S lưu file, phần velocity_smoother sẽ tự động được cập nhật ngay lập tức!\033[0m")
    print("Nhấn Ctrl+C để dừng.\n")

    sync_params(target_path, verbose=False)
    last_mtime = os.path.getmtime(target_path)

    try:
        while True:
            time.sleep(0.5)
            if not os.path.exists(target_path):
                continue
            cur_mtime = os.path.getmtime(target_path)
            if cur_mtime != last_mtime:
                last_mtime = cur_mtime
                time.sleep(0.1)  # Đợi editor hoàn tất ghi file
                updated = sync_params(target_path, verbose=False)
                if updated:
                    last_mtime = os.path.getmtime(target_path)
    except KeyboardInterrupt:
        print("\n[Watcher] Đã dừng theo dõi.")


if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else DEFAULT_YAML
    if '--watch' in sys.argv or '-w' in sys.argv:
        watch_file(target)
    else:
        sync_params(target, verbose=True)

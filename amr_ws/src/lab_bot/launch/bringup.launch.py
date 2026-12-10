#!/usr/bin/env python3

from launch import LaunchDescription

from launch.actions import DeclareLaunchArgument

from launch.substitutions import (
    LaunchConfiguration,
    Command
)

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():

    pkg_share = get_package_share_directory("lab_bot")

    ##########################################################

    urdf_file = os.path.join(
        pkg_share,
        "urdf",
        "lab_robot.urdf.xacro"
    )

    ##########################################################

    lidar_yaml = os.path.join(
        pkg_share,
        "config",
        "rplidar.yaml"
    )

    # Bọc lệnh xacro thành chuỗi string tường minh để tránh lỗi YAML parse trên ROS 2 Humble
    robot_description_content = ParameterValue(
        Command(["xacro ", urdf_file]),
        value_type=str
    )

    ##########################################################

    return LaunchDescription([

        ######################################################
        ##
        ## Robot State Publisher
        ##
        ######################################################

        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            output="screen",
            parameters=[
                {
                    "use_sim_time": False,
                    "robot_description": robot_description_content
                }
            ]
        ),

        Node(
            package="joint_state_publisher",
            executable="joint_state_publisher",
            name="joint_state_publisher",
            output="screen",
            parameters=[{"use_sim_time": False}]
        ),

        ######################################################
        ##
        ## Odom Receiver
        ##
        ######################################################

        Node(

            package="lab_bot",

            executable="odom_receiver.py",

            output="screen",

            parameters=[

                {

                    # "port": "/dev/mcu",
                    "port": "/dev/ttyUSB1",
                    "baudrate": 115200,

                    # MCU odometry increments are 0.1 m per metre.
                    "position_scale": 1.0,

                    "frame_id": "odom",

                    "child_frame_id": "base_footprint"

                }

            ]

        ),

        ######################################################
        ##
        ## CMD Sender (Đã gộp chung vào odom_receiver.py vì dùng 1 cổng /dev/ttyUSB0)
        ##
        ######################################################

        # Node(
        #     package="lab_bot",
        #     executable="cmd_vel_sender.py",
        #     output="screen"
        # ),

        ######################################################
        ##
        ## RPLidar
        ##
        ######################################################

        Node(

            package="rplidar_ros",

            executable="rplidar_composition",

            name="rplidar_node",

            output="screen",

            parameters=[lidar_yaml]

        ),


        Node(
            package="lab_bot",
            executable="scan_filter.py",
            output="screen"
        )

        # Node(
        #     package="tf2_ros",
        #     executable="static_transform_publisher",
        #     name="base_to_lidar_tf",
        #     output="screen",
        #     arguments=["0.0", "0.0", "0.1", "0.0", "0.0", "0.0", "base_link", "lidar_link"]
        # ),


        # Node(
        #     package="tf2_ros",
        #     executable="static_transform_publisher",
        #     name="footprint_to_base_tf",
        #     output="screen",
        #     arguments=["0.0", "0.0", "0.0", "0.0", "0.0", "0.0", "base_footprint", "base_link"]
        # )

    ])

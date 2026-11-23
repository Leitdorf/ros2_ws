import os

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    xacro_fichier = os.path.join(get_package_share_directory('essaim_gz'),
                                 'urdf', 'explorateur.urdf.xacro')
    description = xacro.process_file(xacro_fichier, mappings={'ns': 'robot1'}).toxml()
    return LaunchDescription([
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': description}]),
        Node(package='joint_state_publisher_gui', executable='joint_state_publisher_gui'),
        Node(package='rviz2', executable='rviz2'),
    ])
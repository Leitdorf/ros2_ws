import os

from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    pkg = get_package_share_directory('essaim_gz')
    
    ns = 'robot1'
    description = xacro.process_file(os.path.join(pkg, 'urdf', 'explorateur.urdf.xacro'),
                                     mappings={'ns': ns}).toxml()

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')),
        launch_arguments={'gz_args': ['-r ', PathJoinSubstitution(
            [pkg, 'worlds', LaunchConfiguration('monde')])]}.items())

    rsp = Node(package='robot_state_publisher', executable='robot_state_publisher',
               namespace=ns,
               parameters=[{'robot_description': description, 'use_sim_time': True}])

    apparition = Node(package='ros_gz_sim', executable='create',
                      arguments=['-name', ns, '-topic', f'/{ns}/robot_description',
                                 '-x', '0', '-y', '0', '-z', '0.06'])

    pont = Node(package='ros_gz_bridge', executable='parameter_bridge',
                arguments=[
                    f'/{ns}/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
                    f'/{ns}/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
                    f'/{ns}/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
                    f'/{ns}/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
                    f'/{ns}/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
                    '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
                ],
                remappings=[(f'/{ns}/tf', '/tf')],
                parameters=[{'use_sim_time': True}])

    return LaunchDescription([
        DeclareLaunchArgument('monde', default_value='essai.sdf'),
        gazebo, rsp, apparition, pont])
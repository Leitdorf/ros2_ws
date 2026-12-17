import math
import os
import tempfile
import yaml

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def lancer(context):
    gui = LaunchConfiguration('gui').perform(context) == 'true'
    rviz = LaunchConfiguration('rviz').perform(context) == 'true'
    pkg = get_package_share_directory('essaim_gz')
    n = int(LaunchConfiguration('n').perform(context))
    monde = os.path.join(pkg, 'worlds', LaunchConfiguration('monde').perform(context))
    gui = LaunchConfiguration('gui').perform(context) == 'true'
    xacro_fichier = os.path.join(pkg, 'urdf', 'explorateur.urdf.xacro')

    options = '-r' if gui else '-r -s'          # -s : serveur seul, sans fenêtre
    actions = [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(
                get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')),
            launch_arguments={'gz_args': f'{options} {monde}'}.items()),
        # une seule horloge pour tout le monde
        Node(package='ros_gz_bridge', executable='parameter_bridge', name='pont_horloge',
             arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
                        '/world/decombres/material_color@ros_gz_interfaces/msg/MaterialColor]gz.msgs.MaterialColor']),
             
    ]

    rayon = max(0.6, 0.12 * n)
    robots = [f'robot{i + 1}' for i in range(n)]
    mode = LaunchConfiguration('mode').perform(context)
    portee_camera = float(LaunchConfiguration('portee_camera').perform(context))    
    radio = LaunchConfiguration('radio').perform(context) == 'true'
    relais = LaunchConfiguration('relais').perform(context) == 'true'
    portee_radio = float(LaunchConfiguration('portee_radio').perform(context))
    perte = float(LaunchConfiguration('perte').perform(context))
    fichier_victimes = monde.replace('decombres_', 'victimes_').replace('.sdf', '.yaml')
    with open(fichier_victimes) as f:
        nb_victimes = len(yaml.safe_load(f)['victimes'])
    for i in range(n):
        ns = f'robot{i + 1}'
        angle = round(2 * math.pi * i / n, 2)
        x, y = round(rayon * math.cos(angle), 2), round(rayon * math.sin(angle), 2)
        description = xacro.process_file(xacro_fichier, mappings={'ns': ns}).toxml()

        actions += [
            # 1. la description du robot et ses repères, préfixés par robotN/
            Node(package='robot_state_publisher', executable='robot_state_publisher',
                 namespace=ns,
                 parameters=[{'robot_description': description, 'use_sim_time': True,
                              'frame_prefix': f'{ns}/'}]),
            # 2. le faire apparaître dans Gazebo, tourné vers l'extérieur
            Node(package='ros_gz_sim', executable='create', name=f'apparition_{ns}',
                 arguments=['-name', ns, '-topic', f'/{ns}/robot_description',
                            '-x', f'{x:.2f}', '-y', f'{y:.2f}', '-z', '0.06',
                            '-Y', f'{angle:.2f}']),
            # 3. son pont ROS <-> Gazebo
            Node(package='ros_gz_bridge', executable='parameter_bridge', name=f'pont_{ns}',
                 arguments=[
                     f'/{ns}/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
                     f'/{ns}/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
                     f'/{ns}/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
                     f'/{ns}/camera@sensor_msgs/msg/Image[gz.msgs.Image',
                     f'/{ns}/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
                     f'/{ns}/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
                 ],
                 remappings=[(f'/{ns}/tf', '/tf')],
                 parameters=[{'use_sim_time': True}]),
            # 4. relier son odom au repère commun "world" (= sa position de départ)
            Node(package='tf2_ros', executable='static_transform_publisher',
                 name=f'repere_{ns}',
                 arguments=['--x', f'{x:.2f}', '--y', f'{y:.2f}', '--yaw', f'{angle:.2f}',
                            '--frame-id', 'world', '--child-frame-id', f'{ns}/odom']),
            # 5. le cerveau du robot
            Node(package='essaim_gz', executable='explorateur_gz', namespace=ns,
                 parameters=[{'robots': robots, 'x0': x, 'y0': y, 'yaw0': angle,
                              'radio': radio, 'relais': relais,
                              'use_sim_time': True}]),
        ]
        if mode == 'camera':
            actions.append(Node(package='essaim_gz', executable='detecteur', namespace=ns,
                                parameters=[{'use_sim_time': True}]))
    
        actions += [
        Node(package='essaim_gz', executable='arbitre',
             parameters=[{'fichier': fichier_victimes, 'mode': mode, 'robots': robots,
                          'use_sim_time': True}]),
        Node(package='essaim_sar', executable='base',
             parameters=[{'nb_victimes': nb_victimes, 'nb_robots': n, 'nb_cases': 100,
                          'strategie': f"levy_{'relais' if relais else 'direct'}_p{perte}",
                          'portee': portee_radio,
                          'fichier': os.path.expanduser('~/resultats_gz.csv'),
                          'use_sim_time': True}]),
        ]
        if radio:
            actions.append(Node(package='essaim_gz', executable='radio',
                                parameters=[{'robots': robots, 'portee': portee_radio,
                                            'perte': perte, 'use_sim_time': True}]))
    

    if rviz:
        chemin = os.path.join(tempfile.gettempdir(), f'essaim_{n}.rviz')
        with open(chemin, 'w') as f:
            f.write(config_rviz(n))
        actions.append(Node(package='rviz2', executable='rviz2', arguments=['-d', chemin],
                            parameters=[{'use_sim_time': True}]))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('n', default_value='3'),
        DeclareLaunchArgument('monde', default_value='decombres_1.sdf'),
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument('rviz', default_value='true'),
        DeclareLaunchArgument('mode', default_value='camera'),
        DeclareLaunchArgument('portee_camera', default_value='1.0'),
        DeclareLaunchArgument('radio', default_value='true'),
        DeclareLaunchArgument('portee_radio', default_value='3.0'),
        DeclareLaunchArgument('perte', default_value='0.1'),
        DeclareLaunchArgument('relais', default_value='false'),
        OpaqueFunction(function=lancer),
    ])

COULEURS = [(255, 80, 0), (0, 160, 255), (60, 200, 90), (230, 40, 160),
            (255, 200, 0), (140, 90, 255), (0, 200, 200), (255, 255, 255)]


def config_rviz(n):
    """Texte d'une config RViz avec un RobotModel et un LaserScan par robot."""
    affichages = '''    - Class: rviz_default_plugins/Grid
      Name: Grille
      Enabled: true
      Cell Size: 1
      Plane Cell Count: 12
    - Class: rviz_default_plugins/TF
      Name: TF
      Enabled: false
'''
    for i in range(n):
        ns = f'robot{i + 1}'
        r, g, b = COULEURS[i % len(COULEURS)]
        affichages += f'''    - Class: rviz_default_plugins/RobotModel
      Name: {ns}
      Enabled: true
      TF Prefix: {ns}
      Description Source: Topic
      Description Topic:
        Value: /{ns}/robot_description
        Depth: 5
        Durability Policy: Transient Local
        History Policy: Keep Last
        Reliability Policy: Reliable
    - Class: rviz_default_plugins/LaserScan
      Name: lidar {ns}
      Enabled: true
      Topic:
        Value: /{ns}/scan
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Best Effort
      Style: Flat Squares
      Size (m): 0.05
      Color Transformer: FlatColor
      Color: {r}; {g}; {b}
'''
    return f'''Panels:
  - Class: rviz_common/Displays
    Name: Displays
Visualization Manager:
  Class: ""
  Displays:
{affichages}  Global Options:
    Fixed Frame: world
    Background Color: 48; 48; 48
  Tools:
    - Class: rviz_default_plugins/MoveCamera
  Views:
    Current:
      Class: rviz_default_plugins/Orbit
      Name: Current View
      Distance: 14
      Pitch: 1.3
      Yaw: 0
      Focal Point:
        X: 0
        Y: 0
        Z: 0
      Target Frame: <Fixed Frame>
Window Geometry:
  Width: 1200
  Height: 800
'''
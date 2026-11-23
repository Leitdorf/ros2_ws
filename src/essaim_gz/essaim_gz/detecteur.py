import math

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, LaserScan
from turtlesim.msg import Pose

from mes_interfaces.msg import Victime

HFOV = 1.2                          # champ horizontal de la caméra (rad), comme dans le xacro
BAS = np.array([5, 150, 60])        # orange en HSV (OpenCV : H de 0 à 180)
HAUT = np.array([25, 255, 255])
AIRE_MIN = 30                       # pixels : en dessous, c'est du bruit


class Detecteur(Node):
    def __init__(self):
        super().__init__('detecteur')
        self.declare_parameter('portee_camera', 1.5)
        self.moi = self.get_namespace().strip('/')
        self.pose = None
        self.scan = None
        self.deja = []                                  # mes détections déjà publiées
        self.pub = self.create_publisher(Victime, '/detections', 10)
        self.create_subscription(Image, 'camera', self.cb_image, 10)
        self.create_subscription(LaserScan, 'scan', self.cb_scan, 10)
        self.create_subscription(Pose, 'pose', self.cb_pose, 10)

    def cb_scan(self, msg):
        self.scan = msg

    def cb_pose(self, msg):
        self.pose = msg

    def angle_colonne(self, u, largeur):
        """Angle (rad, positif à gauche) d'une colonne de l'image."""
        f = (largeur / 2) / math.tan(HFOV / 2)
        return math.atan((largeur / 2 - u) / f)

    def distance_lidar(self, angle):
        """Plus petite distance vue par le lidar autour de cet angle (±2°)."""
        s = self.scan
        n = len(s.ranges)
        i = int((angle - s.angle_min) / s.angle_increment)
        d = [s.ranges[k % n] for k in range(i - 2, i + 3)]
        return min(r if math.isfinite(r) else s.range_max for r in d)

    def cb_image(self, msg):
        if self.pose is None or self.scan is None:
            return
        if abs(self.pose.angular_velocity) > 0.3:
            return                                      # en pleine rotation : angle faux
        rgb = np.frombuffer(bytes(msg.data), np.uint8).reshape(msg.height, msg.width, 3)
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
        masque = cv2.inRange(hsv, BAS, HAUT)
        n, _, stats, centres = cv2.connectedComponentsWithStats(masque)
        for k in range(1, n):                           # la composante 0 est le fond
            if stats[k, cv2.CC_STAT_AREA] < AIRE_MIN:
                continue
            a = self.angle_colonne(centres[k][0], msg.width)
            d = self.distance_lidar(a)
            if d > self.get_parameter('portee_camera').value:
                continue
            cap = self.pose.theta + a
            x = self.pose.x + (d + 0.05) * math.cos(cap)    # +5 cm : du bord au centre
            y = self.pose.y + (d + 0.05) * math.sin(cap)
            if any(math.hypot(x - dx, y - dy) < 0.5 for (dx, dy) in self.deja):
                continue                                # déjà annoncée
            self.deja.append((x, y))
            self.pub.publish(Victime(id=-1, x=x, y=y, trouvee_par=self.moi))
            self.get_logger().info(f'Orange vu à {d:.1f} m, {math.degrees(a):.0f}° → ({x:.1f}, {y:.1f})')


def main():
    rclpy.init()
    rclpy.spin(Detecteur())
    rclpy.shutdown()
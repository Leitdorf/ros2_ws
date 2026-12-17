import math

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from turtlesim.msg import Pose

from essaim_sar.cerveau import Cerveau
from mes_interfaces.msg import CaseVisitee

SEUIL = 0.5              # obstacle à moins de 0,5 m devant : on se détourne


def lacet(q):
    """Angle autour de z à partir d'un quaternion."""
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


class ExplorateurGz(Node):
    def __init__(self):
        super().__init__('explorateur')
        self.declare_parameter('robots', ['robot1'])
        self.declare_parameter('partage', True)
        self.declare_parameter('portee', 0.0)
        self.declare_parameter('x0', 0.0)       # position de départ dans le repère commun
        self.declare_parameter('y0', 0.0)
        self.declare_parameter('yaw0', 0.0)
        self.declare_parameter('vitesse', 0.4)
        self.declare_parameter('radio', True)
        self.declare_parameter('relais', False)     # utilisé en partie D

        self.moi = self.get_namespace().strip('/')
        self.cerveau = Cerveau(xmin=-5.0, ymin=-5.0, cote=10.0, nb_cases=10,
                               vitesse=self.get_parameter('vitesse').value)
        self.pose = None          # (x, y, theta) dans le repère commun
        self.scan = None
        self.ma_case = -1
        self.voisins = {}

        self.pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.pub_pose = self.create_publisher(Pose, 'pose', 10)
        self.pub_case = self.create_publisher(CaseVisitee, '/cases_visitees', 50)
        self.create_subscription(Odometry, 'odom', self.cb_odom, 10)
        self.create_subscription(LaserScan, 'scan', self.cb_scan, 10)
        self.create_subscription(CaseVisitee, '/cases_visitees', self.cb_case, 50)

        sujet = 'radio/cases' if self.get_parameter('radio').value else '/cases_visitees'
        self.create_subscription(CaseVisitee, sujet, self.cb_case, 50)
        for nom in self.get_parameter('robots').value:
            if nom != self.moi:
                self.create_subscription(
                    Pose, f'/{nom}/pose',
                    lambda msg, nom=nom: self.cb_voisin(nom, msg), 10)
        self.create_timer(0.1, self.boucle)
        self.create_timer(20.0, self.bilan)

    # ---------- capteurs ----------
    def cb_odom(self, msg):
        x0 = self.get_parameter('x0').value
        y0 = self.get_parameter('y0').value
        yaw0 = self.get_parameter('yaw0').value
        p = msg.pose.pose
        c, s = math.cos(yaw0), math.sin(yaw0)
        x = x0 + c * p.position.x - s * p.position.y
        y = y0 + s * p.position.x + c * p.position.y
        theta = yaw0 + lacet(p.orientation)
        self.pose = (x, y, theta)
        self.pub_pose.publish(Pose(x=x, y=y, theta=theta, angular_velocity=msg.twist.twist.angular.z))

        index = self.cerveau.case(x, y)
        if index != self.ma_case:
            self.ma_case = index
            self.cerveau.noter_visite(index)                  # je note ma case moi-même
            self.pub_case.publish(CaseVisitee(robot=self.moi, x=x, y=y, index=index))

    def cb_scan(self, msg):
        self.scan = msg

    def cb_case(self, msg):
        if not self.get_parameter('partage').value or msg.robot == self.moi:
            return                                        # ma propre case : déjà notée
        if not self.get_parameter('radio').value and self.pose is not None:
            portee = self.get_parameter('portee').value   # ancien mode, sans nœud radio
            if portee > 0 and math.hypot(self.pose[0] - msg.x, self.pose[1] - msg.y) > portee:
                return
        nouvelle = self.cerveau.visites[msg.index] == 0
        self.cerveau.noter_visite(msg.index)
        if nouvelle and self.get_parameter('relais').value and self.pose is not None:
            # je fais suivre une seule fois, sous mon nom : l'info voyage de robot en robot
            self.pub_case.publish(CaseVisitee(robot=self.moi, x=self.pose[0],
                                              y=self.pose[1], index=msg.index))



    def bilan(self):
        connues = sum(1 for v in self.cerveau.visites if v > 0)
        self.get_logger().info(f'je connais {connues} cases sur 100')

    def cb_voisin(self, nom, msg):
        self.voisins[nom] = (msg.x, msg.y, self.get_clock().now())

    def voisins_valides(self):
        """Voisins récents (moins d'1 s) et à portée radio."""
        maintenant = self.get_clock().now()
        portee = self.get_parameter('portee').value
        for (x, y, instant) in self.voisins.values():
            if (maintenant - instant).nanoseconds / 1e9 > 1.0:
                continue
            if portee > 0 and math.hypot(self.pose[0] - x, self.pose[1] - y) > portee:
                continue
            yield x, y

    def direction_libre(self):
        """None si la voie est libre devant, sinon l'angle (repère du robot) le plus dégagé."""
        s = self.scan
        n = len(s.ranges)
        d = [r if math.isfinite(r) else s.range_max for r in s.ranges]

        def plus_proche(angle, demi):
            """Distance minimale vue dans le secteur [angle - demi, angle + demi]."""
            i0 = int((angle - demi - s.angle_min) / s.angle_increment)
            i1 = int((angle + demi - s.angle_min) / s.angle_increment)
            return min(d[i % n] for i in range(i0, i1 + 1))

        if plus_proche(0.0, math.radians(30)) > SEUIL:
            return None
        candidats = [math.radians(a) for a in range(-180, 180, 15)]
        return max(candidats, key=lambda a: (plus_proche(a, math.radians(20)), -abs(a)))

    # ---------- boucle ----------
    def boucle(self):
        if self.pose is None or self.scan is None:
            return                                # pas encore de capteurs
        x, y, theta = self.pose
        libre = self.direction_libre()
        cap_libre = None if libre is None else theta + libre
        v, w = self.cerveau.commande(x, y, theta, list(self.voisins_valides()), cap_libre)
        cmd = Twist()
        cmd.linear.x = v
        cmd.angular.z = w
        self.pub.publish(cmd)


def main():
    rclpy.init()
    rclpy.spin(ExplorateurGz())
    rclpy.shutdown()
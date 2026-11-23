import math

import rclpy
import yaml
from rclpy.node import Node
from turtlesim.msg import Pose

from mes_interfaces.msg import Victime
from ros_gz_interfaces.msg import Entity, MaterialColor
from std_msgs.msg import ColorRGBA

class Arbitre(Node):
    """Connaît la vraie position des victimes et valide ce que les robots annoncent."""

    def __init__(self):
        super().__init__('arbitre')
        self.declare_parameter('fichier', '')
        self.declare_parameter('mode', 'camera')        # 'camera' ou 'proximite'
        self.declare_parameter('robots', ['robot1'])
        self.declare_parameter('rayon', 0.6)            # mode proximite
        self.declare_parameter('tolerance', 0.6)        # mode camera : erreur acceptée (m)

        with open(self.get_parameter('fichier').value) as f:
            donnees = yaml.safe_load(f)
        self.cachees = {v['id']: (v['x'], v['y']) for v in donnees['victimes']}
        self.trouvees = {}
        self.faux_positifs = 0

        self.pub = self.create_publisher(Victime, '/victimes_trouvees', 10)
        self.pub_couleur = self.create_publisher(MaterialColor, '/world/decombres/material_color', 10)
        mode = self.get_parameter('mode').value
        if mode == 'proximite':
            for nom in self.get_parameter('robots').value:
                self.create_subscription(
                    Pose, f'/{nom}/pose',
                    lambda msg, nom=nom: self.cb_pose(nom, msg), 10)
        else:
            self.create_subscription(Victime, '/detections', self.cb_detection, 10)
        self.get_logger().info(f'Mode {mode}, {len(self.cachees)} victimes à trouver')

    def valider(self, i, nom):
        x, y = self.cachees.pop(i)
        self.trouvees[i] = (x, y)
        self.pub.publish(Victime(id=i, x=x, y=y, trouvee_par=nom))
        self.get_logger().info(f'Victime {i} trouvée par {nom} en ({x:.1f}, {y:.1f})')
        # dans Gazebo, la victime passe au vert
        vert = ColorRGBA(r=0.1, g=0.8, b=0.1, a=1.0)
        self.pub_couleur.publish(MaterialColor(
            entity=Entity(name=f'victime{i}::link::v'), ambient=vert, diffuse=vert))


    def cb_pose(self, nom, pose):
        rayon = self.get_parameter('rayon').value
        for i, (x, y) in list(self.cachees.items()):
            if math.hypot(pose.x - x, pose.y - y) < rayon:
                self.valider(i, nom)

    def cb_detection(self, msg):
        tol = self.get_parameter('tolerance').value
        # 1. une victime pas encore trouvée assez proche ?
        candidats = [(math.hypot(msg.x - x, msg.y - y), i) for i, (x, y) in self.cachees.items()]
        if candidats:
            d, i = min(candidats)
            if d < tol:
                self.valider(i, msg.trouvee_par)
                return
        # 2. une victime déjà trouvée : simple doublon
        if any(math.hypot(msg.x - x, msg.y - y) < tol for (x, y) in self.trouvees.values()):
            return
        # 3. rien du tout à cet endroit
        self.faux_positifs += 1
        self.get_logger().warn(
            f'Faux positif n°{self.faux_positifs} de {msg.trouvee_par} en ({msg.x:.1f}, {msg.y:.1f})')


def main():
    rclpy.init()
    rclpy.spin(Arbitre())
    rclpy.shutdown()
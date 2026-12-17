import math
import random

import rclpy
from rclpy.node import Node
from turtlesim.msg import Pose

from mes_interfaces.msg import CaseVisitee


class Radio(Node):
    """Simule la radio : relaie chaque message aux robots à portée, avec des pertes."""

    def __init__(self):
        super().__init__('radio')
        self.declare_parameter('robots', ['robot1'])
        self.declare_parameter('portee', 3.0)       # m ; 0 = portée infinie
        self.declare_parameter('perte', 0.0)        # probabilité de perdre un message
        self.declare_parameter('graine', 0)

        self.rng = random.Random(self.get_parameter('graine').value)
        self.positions = {}
        self.sorties = {}
        self.livres = self.hors_portee = self.perdus = 0
        for nom in self.get_parameter('robots').value:
            self.create_subscription(
                Pose, f'/{nom}/pose',
                lambda msg, nom=nom: self.cb_pose(nom, msg), 10)
            self.sorties[nom] = self.create_publisher(CaseVisitee, f'/{nom}/radio/cases', 50)
        self.create_subscription(CaseVisitee, '/cases_visitees', self.cb_message, 50)
        self.create_timer(10.0, self.bilan)

    def cb_pose(self, nom, msg):
        self.positions[nom] = (msg.x, msg.y)

    def cb_message(self, msg):
        depart = self.positions.get(msg.robot)
        if depart is None:
            return                                  # émetteur inconnu (pas encore de pose)
        portee = self.get_parameter('portee').value
        perte = self.get_parameter('perte').value
        for nom, sortie in self.sorties.items():
            if nom == msg.robot or nom not in self.positions:
                continue
            arrivee = self.positions[nom]
            d = math.hypot(depart[0] - arrivee[0], depart[1] - arrivee[1])
            if portee > 0 and d > portee:
                self.hors_portee += 1
                continue
            if self.rng.random() < perte:
                self.perdus += 1
                continue
            sortie.publish(msg)
            self.livres += 1

    def bilan(self):
        total = self.livres + self.hors_portee + self.perdus
        if total:
            self.get_logger().info(
                f'{self.livres} livrés ({100 * self.livres / total:.0f} %), '
                f'{self.hors_portee} hors de portée, {self.perdus} perdus')


def main():
    rclpy.init()
    rclpy.spin(Radio())
    rclpy.shutdown()
"""Le cerveau d'un explorateur : marche de Lévy, répulsion et carte partagée.

Aucune dépendance à ROS : le même code peut servir pour turtlesim, Gazebo
et plus tard les vrais robots. Le nœud ROS lui donne la position, les voisins
et la direction libre ; le cerveau répond par une vitesse et une rotation.
"""
import math
import random


def ecart_angle(a, b):
    """Différence a - b ramenée entre -pi et pi."""
    return math.atan2(math.sin(a - b), math.cos(a - b))


class Cerveau:
    def __init__(self, xmin, ymin, cote, nb_cases, vitesse=0.4, vitesse_rotation=1.5,
                 mu=2.0, rayon_repulsion=0.8, marge=0.5, dt=0.1):
        self.xmin, self.ymin, self.cote, self.nb = xmin, ymin, cote, nb_cases
        self.taille_case = cote / nb_cases
        self.vitesse, self.vitesse_rotation = vitesse, vitesse_rotation
        self.mu, self.rayon_repulsion, self.marge, self.dt = mu, rayon_repulsion, marge, dt
        self.visites = [0] * (nb_cases * nb_cases)
        self.cap = random.uniform(-math.pi, math.pi)
        self.reste = 1.0

    # ---------- carte de couverture ----------
    def case(self, x, y):
        """Numéro de la case qui contient le point (x, y)."""
        cx = min(max(int((x - self.xmin) / self.taille_case), 0), self.nb - 1)
        cy = min(max(int((y - self.ymin) / self.taille_case), 0), self.nb - 1)
        return cy * self.nb + cx

    def noter_visite(self, index):
        self.visites[index] += 1

    # ---------- marche de Lévy ----------
    def longueur_levy(self):
        u = max(random.random(), 1e-6)
        return min(0.5 * u ** (-1.0 / (self.mu - 1.0)), 0.75 * self.cote)

    def dans_arene(self, x, y):
        m = self.marge
        return (self.xmin + m < x < self.xmin + self.cote - m
                and self.ymin + m < y < self.ymin + self.cote - m)

    def nouveau_pas(self, x, y):
        """8 candidats qui restent dans l'arène, on garde la case la moins fouillée."""
        meilleur = None
        for _ in range(8):
            cap = random.uniform(-math.pi, math.pi)
            longueur = self.longueur_levy()
            tx, ty = x + longueur * math.cos(cap), y + longueur * math.sin(cap)
            if not self.dans_arene(tx, ty):
                continue
            score = self.visites[self.case(tx, ty)] + random.random() * 0.5
            if meilleur is None or score < meilleur[0]:
                meilleur = (score, cap, longueur)
        if meilleur is None:
            meilleur = (0, random.uniform(-math.pi, math.pi), 1.0)
        _, self.cap, self.reste = meilleur

    # ---------- décision ----------
    def commande(self, x, y, theta, voisins, cap_libre=None):
        """Renvoie (vitesse linéaire, vitesse angulaire).

        voisins   : liste de (x, y) des voisins encore valides
        cap_libre : direction absolue dégagée si un obstacle est devant, sinon None
        """
        # 1. répulsion : s'éloigner des voisins trop proches
        rx = ry = 0.0
        for (vx, vy) in voisins:
            d = math.hypot(x - vx, y - vy)
            if 1e-3 < d < self.rayon_repulsion:
                rx += (x - vx) / d ** 2
                ry += (y - vy) / d ** 2
        if rx or ry:
            self.cap = math.atan2(ry, rx)
            self.reste = max(self.reste, 0.5)
        # 2. pas de Lévy terminé : choisir le suivant
        if self.reste <= 0.0:
            self.nouveau_pas(x, y)
        # 3. obstacle devant : il a le dernier mot
        if cap_libre is not None:
            self.cap = cap_libre
            self.reste = max(self.reste, 0.5)
        # 4. tourner vers le cap, avancer seulement si on est bien orienté
        err = ecart_angle(self.cap, theta)
        w = max(-self.vitesse_rotation, min(self.vitesse_rotation, 3.0 * err))
        v = 0.0
        if abs(err) < 0.3:
            v = self.vitesse
            self.reste -= v * self.dt
        return v, w
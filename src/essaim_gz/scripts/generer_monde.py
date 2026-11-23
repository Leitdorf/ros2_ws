"""Génère une arène de décombres pour Gazebo, à partir d'une graine.

Exemple : python3 generer_monde.py --graine 1
Crée worlds/decombres_1.sdf et worlds/victimes_1.yaml
"""
import argparse
import math
import os
import random

import yaml

COTE = 10.0          # arène de 10 x 10 m, centrée sur (0, 0)
GRIS = (0.55, 0.55, 0.55)
MUR = (0.35, 0.35, 0.4)
ORANGE = (1.0, 0.45, 0.0)

DEBUT = '''<?xml version="1.0"?>
<sdf version="1.9">
  <world name="decombres">
    <physics name="1ms" type="ignored">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>
    <light type="directional" name="soleil">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.8 0.8 0.8 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <direction>-0.5 0.1 -0.9</direction>
    </light>
    <model name="sol">
      <static>true</static>
      <link name="link">
        <collision name="c"><geometry><plane><normal>0 0 1</normal><size>14 14</size></plane></geometry></collision>
        <visual name="v"><geometry><plane><normal>0 0 1</normal><size>14 14</size></plane></geometry>
          <material><ambient>0.45 0.4 0.35 1</ambient><diffuse>0.45 0.4 0.35 1</diffuse></material></visual>
      </link>
    </model>
'''
FIN = '''  </world>
</sdf>
'''


def boite(nom, x, y, z, sx, sy, sz, lacet, couleur):
    """Texte SDF d'une boîte statique."""
    r, g, b = couleur
    taille = f'{sx:.2f} {sy:.2f} {sz:.2f}'
    return f'''    <model name="{nom}">
      <static>true</static>
      <pose>{x:.2f} {y:.2f} {z:.3f} 0 0 {lacet:.2f}</pose>
      <link name="link">
        <collision name="c"><geometry><box><size>{taille}</size></box></geometry></collision>
        <visual name="v"><geometry><box><size>{taille}</size></box></geometry>
          <material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse></material></visual>
      </link>
    </model>
'''


def murs():
    """4 murs de 0,2 m d'épaisseur et 0,5 m de haut autour de l'arène."""
    d = COTE / 2 + 0.1
    long = COTE + 0.4
    return (boite('mur_nord', 0, d, 0.25, long, 0.2, 0.5, 0, MUR)
            + boite('mur_sud', 0, -d, 0.25, long, 0.2, 0.5, 0, MUR)
            + boite('mur_est', d, 0, 0.25, 0.2, long, 0.5, 0, MUR)
            + boite('mur_ouest', -d, 0, 0.25, 0.2, long, 0.5, 0, MUR))


def coupe_bloc(ax, ay, bx, by, bloc):
    """Vrai si le segment A -> B traverse le bloc (un rectangle tourné de lacet)."""
    cx, cy, _, sx, sy, lacet = bloc
    c, s = math.cos(-lacet), math.sin(-lacet)

    def local(x, y):                    # coordonnées dans le repère du bloc
        dx, dy = x - cx, y - cy
        return dx * c - dy * s, dx * s + dy * c

    (x0, y0), (x1, y1) = local(ax, ay), local(bx, by)
    t_min, t_max = 0.0, 1.0             # morceau du segment encore dans le rectangle
    for p0, p1, demi in ((x0, x1, sx / 2), (y0, y1, sy / 2)):
        d = p1 - p0
        if abs(d) < 1e-9:               # segment parallèle à ces deux côtés
            if abs(p0) > demi:
                return False
            continue
        t0, t1 = (-demi - p0) / d, (demi - p0) / d
        if t0 > t1:
            t0, t1 = t1, t0
        t_min, t_max = max(t_min, t0), min(t_max, t1)
        if t_min > t_max:
            return False
    return True


def visible(x, y, blocs):
    """Vrai si aucun bloc n'est sur la ligne droite entre le centre et (x, y)."""
    return not any(coupe_bloc(0.0, 0.0, x, y, b) for b in blocs)


def generer(graine, nb_obstacles, nb_victimes, cachees_min=0):
    rng = random.Random(graine)
    texte = DEBUT + murs()

    # blocs de béton : pas à moins de 1,5 m du centre (départ des robots)
    blocs = []                                  # (x, y, rayon, sx, sy, lacet)
    while len(blocs) < nb_obstacles:
        sx, sy = rng.uniform(0.3, 1.2), rng.uniform(0.3, 1.2)
        sz = rng.uniform(0.3, 0.6)
        rayon = math.hypot(sx, sy) / 2
        x = rng.uniform(-COTE / 2 + 0.5, COTE / 2 - 0.5)
        y = rng.uniform(-COTE / 2 + 0.5, COTE / 2 - 0.5)
        if math.hypot(x, y) < 1.5 + rayon:
            continue
        lacet = rng.uniform(-math.pi, math.pi)
        texte += boite(f'bloc{len(blocs)}', x, y, sz / 2, sx, sy, sz, lacet, GRIS)
        blocs.append((x, y, rayon, sx, sy, lacet))

    # victimes : à plus de 2 m du centre, jamais dans un bloc
    victimes = []
    essais = 0
    while len(victimes) < nb_victimes:
        essais += 1
        if essais > 100000:
            raise RuntimeError(f'Impossible de cacher {cachees_min} victimes avec cette graine')
        x = rng.uniform(-COTE / 2 + 0.7, COTE / 2 - 0.7)
        y = rng.uniform(-COTE / 2 + 0.7, COTE / 2 - 0.7)
        if math.hypot(x, y) < 2.0:
            continue
        if any(math.hypot(x - bx, y - by) < r + 0.4 for (bx, by, r, *_) in blocs):
            continue
        vue = visible(x, y, blocs)
        cachees = sum(not v['visible'] for v in victimes)
        places = nb_victimes - len(victimes)
        if vue and cachees_min - cachees >= places:
            continue                            # il manque encore des cachées : on refuse
        i = len(victimes)
        texte += boite(f'victime{i}', x, y, 0.075, 0.5, 0.2, 0.15,
                       rng.uniform(-math.pi, math.pi), ORANGE)
        victimes.append({'id': i, 'x': round(x, 2), 'y': round(y, 2), 'visible': vue})

    return texte + FIN, victimes

def main():
    parser = argparse.ArgumentParser(description='Génère un monde de décombres')
    parser.add_argument('--graine', type=int, default=1)
    parser.add_argument('--obstacles', type=int, default=15)    
    parser.add_argument('--victimes', type=int, default=5)
    parser.add_argument('--cachees-min', type=int, default=0,
                        help='nombre minimum de victimes cachées depuis le centre')
    args = parser.parse_args()

    sdf, victimes = generer(args.graine, args.obstacles, args.victimes, args.cachees_min)
    dossier = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'worlds')
    chemin_sdf = os.path.join(dossier, f'decombres_{args.graine}.sdf')
    chemin_yaml = os.path.join(dossier, f'victimes_{args.graine}.yaml')
    with open(chemin_sdf, 'w') as f:
        f.write(sdf)
    with open(chemin_yaml, 'w') as f:
        yaml.safe_dump({'graine': args.graine, 'victimes': victimes}, f, sort_keys=False)
    print(f'Monde écrit : {os.path.normpath(chemin_sdf)}')
    print(f'Victimes    : {os.path.normpath(chemin_yaml)}')
    for v in victimes:
        etat = 'visible' if v['visible'] else 'cachée'
        print(f"  victime {v['id']} en ({v['x']}, {v['y']}) : {etat}")
    nb_vues = sum(v['visible'] for v in victimes)
    print(f'{nb_vues}/{len(victimes)} victimes visibles depuis le centre')


if __name__ == '__main__':
    main()
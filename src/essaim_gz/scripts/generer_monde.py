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


def generer(graine, nb_obstacles, nb_victimes):
    rng = random.Random(graine)
    texte = DEBUT + murs()

    # blocs de béton : pas à moins de 1,5 m du centre (départ des robots)
    blocs = []                                  # (x, y, rayon)
    while len(blocs) < nb_obstacles:
        sx, sy = rng.uniform(0.3, 1.2), rng.uniform(0.3, 1.2)
        sz = rng.uniform(0.3, 0.6)
        rayon = math.hypot(sx, sy) / 2
        x = rng.uniform(-COTE / 2 + 0.5, COTE / 2 - 0.5)
        y = rng.uniform(-COTE / 2 + 0.5, COTE / 2 - 0.5)
        if math.hypot(x, y) < 1.5 + rayon:
            continue
        texte += boite(f'bloc{len(blocs)}', x, y, sz / 2, sx, sy, sz,
                       rng.uniform(-math.pi, math.pi), GRIS)
        blocs.append((x, y, rayon))

    # victimes : à plus de 2 m du centre, jamais dans un bloc
    victimes = []
    while len(victimes) < nb_victimes:
        x = rng.uniform(-COTE / 2 + 0.7, COTE / 2 - 0.7)
        y = rng.uniform(-COTE / 2 + 0.7, COTE / 2 - 0.7)
        if math.hypot(x, y) < 2.0:
            continue
        if any(math.hypot(x - bx, y - by) < r + 0.4 for (bx, by, r) in blocs):
            continue
        i = len(victimes)
        texte += boite(f'victime{i}', x, y, 0.075, 0.5, 0.2, 0.15,
                       rng.uniform(-math.pi, math.pi), ORANGE)
        victimes.append({'id': i, 'x': round(x, 2), 'y': round(y, 2)})

    return texte + FIN, victimes


def main():
    parser = argparse.ArgumentParser(description='Génère un monde de décombres')
    parser.add_argument('--graine', type=int, default=1)
    parser.add_argument('--obstacles', type=int, default=15)
    parser.add_argument('--victimes', type=int, default=5)
    args = parser.parse_args()

    sdf, victimes = generer(args.graine, args.obstacles, args.victimes)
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
        print(f"  victime {v['id']} en ({v['x']}, {v['y']})")


if __name__ == '__main__':
    main()
# Essaim de robots pour la recherche et le sauvetage (ROS 2)

Un essaim de robots explore une zone sinistrée pour y retrouver des victimes. Il n'y a **pas de chef** : chaque robot décide seul, à partir de ce qu'il voit et de ce que lui disent ses voisins. L'essaim doit aussi **continuer la mission quand un robot tombe en panne**.

Le projet est développé sous **ROS 2 Jazzy** en Python (`rclpy`). Il est simulé d'abord dans `turtlesim` (étape 1), puis dans **Gazebo** avec capteurs et obstacles (étape 2). L'étape 3 le portera sur de vrais robots.

![Comparaison des stratégies](strategies.png)

## Étape 1 : turtlesim

- **N robots** (de 2 à 8) partent du centre d'une arène de 11 × 11 m.
- **5 victimes** sont placées au hasard (selon une graine reproductible), à plus de 2 m du centre. Un robot détecte une victime à moins de 0,6 m.
- **Une station de base** chronomètre la mission, mesure la couverture de la zone et enregistre chaque mission dans un CSV.
- On peut **simuler une panne** (un robot disparaît à un instant donné) et une **portée radio limitée**.

### Trois stratégies d'exploration

| Stratégie | Principe | Coordination |
|---|---|---|
| `levy` | Marche de Lévy (beaucoup de petits pas, quelques grands sauts), répulsion entre robots, rebond de billard sur les murs | Carte de couverture partagée (grille 11 × 11) : chaque robot évite les cases déjà visitées par les autres |
| `bandes` | La zone est découpée en 10 allées verticales, parcourues en zigzag (boustrophédon) | Partage des allées au départ. **Réparation locale** : si un robot se tait plus d'1 s, ses deux voisins vivants se partagent ses allées restantes. Un robot qui a fini repasse en Lévy |
| `frontiere` | Chaque robot va vers la case non visitée la plus proche **dans sa cellule de Voronoï** (les cases plus proches de lui que des autres robots) | Carte partagée et positions des voisins. Si sa cellule est vide, il va vers la case libre la plus proche |

### Résultats

**90 missions** : 3 stratégies × 2, 4 et 8 robots × avec ou sans panne × 5 graines. Les valeurs sont des **médianes** du temps pour trouver les 5 victimes. Le graphique montre aussi le min et le max.

| Stratégie | 2 robots | 4 robots | 8 robots |
|---|---|---|---|
| Lévy + carte, sans panne | 60,8 s | 33,4 s | 21,1 s |
| Bandes, sans panne | **35,2 s** | **23,2 s** | **11,8 s** |
| Frontière, sans panne | 51,4 s | 32,3 s | 18,4 s |
| Lévy + carte, panne à 5 s | 146,3 s | 56,6 s | 21,7 s |
| Bandes, panne à 5 s | **76,9 s** | **23,1 s** | **16,5 s** |
| Frontière, panne à 5 s | 94,9 s | 25,2 s | 21,3 s |

**Ce que l'on peut conclure :**

- **Les 90 missions ont réussi**, panne comprise. La réparation locale de la stratégie en bandes fonctionne.
- **Les bandes sont les plus rapides et les plus régulières**, avec ou sans panne. Avec 2 robots, leurs temps vont de 33,9 à 35,6 s, contre 31,5 à 179,5 s pour Lévy.
- **Avec 2 robots, une panne laisse un seul robot**, qui doit faire tout le travail. On s'attend donc à un temps environ × 2. Les bandes font × 2,18 : la réparation reprend le travail sans presque rien perdre. Lévy fait × 2,41.
- **La stratégie frontière n'apporte pas le gain attendu** : ses temps sont proches de ceux de Lévy. Une case est marquée « visitée » dès qu'un robot y entre, alors qu'il détecte à 0,6 m. Le robot visite donc les 121 cases une à une, et tourne sur place à chaque fois.
- **Limite statistique** : avec 5 graines par configuration, les écarts de moins de 30 % environ ne sont pas significatifs. Par exemple, Frontière à 4 robots semble plus rapide *avec* une panne (× 0,78), ce qui relève du hasard.

Une expérience précédente (5 graines, stratégie Lévy) montre que la carte partagée réduit le temps moyen de 13 à 32 % par rapport à des robots qui ne partagent rien. Les plages min-max se chevauchent toutefois beaucoup (`temps_vs_robots.png`).

### Lancer l'étape 1

Prérequis : Ubuntu 24.04 (ou WSL2), ROS 2 Jazzy et `turtlesim`.

```bash
cd ~/ros2_ws && colcon build --symlink-install && source install/setup.bash
```

Une mission avec 4 robots, en stratégie bandes :

```bash
ros2 launch essaim_sar sar.launch.py n:=4 strategie:=bandes
```

| Argument | Défaut | Rôle |
|---|---|---|
| `n` | `4` | Nombre de robots |
| `strategie` | `levy` | `levy`, `bandes` ou `frontiere` |
| `graine` | `42` | Position des victimes (reproductible) |
| `partage` | `true` | Carte de couverture partagée ou non |
| `panne` | `aucune` | Nom du robot qui tombe en panne, par exemple `turtle2` |
| `t_panne` | `20` | Instant de la panne, en secondes après le départ |
| `portee` | `0` | Portée radio en mètres (`0` = illimitée) |

Une panne de `turtle2` après 5 s :

```bash
ros2 launch essaim_sar sar.launch.py n:=4 strategie:=bandes panne:=turtle2 t_panne:=5
```

Reproduire la comparaison (90 missions, environ 1 h 30), puis l'analyser :

```bash
bash experience_strategies.sh && python3 analyse_strategies.py
```

### Architecture de l'étape 1

```
src/
├── essaim_sar/
│   ├── essaim_sar/explorateur.py  # un nœud par robot (dans son namespace) : les 3 stratégies
│   ├── essaim_sar/victimes.py     # place les victimes et détecte quand un robot les trouve
│   ├── essaim_sar/base.py         # chronomètre, couverture, écriture du CSV
│   └── launch/sar.launch.py       # crée les robots, les couleurs, la panne
└── mes_interfaces/msg/
    ├── Victime.msg                # id, x, y, trouvee_par
    └── CaseVisitee.msg            # robot, x, y, index de la case
```

| Topic | Type | Rôle |
|---|---|---|
| `/turtleN/pose` | `turtlesim/Pose` | Position de chaque robot, qui sert aussi de battement de cœur pour détecter les pannes |
| `/cases_visitees` | `mes_interfaces/CaseVisitee` | Carte de couverture partagée |
| `/victimes_trouvees` | `mes_interfaces/Victime` | Victimes découvertes |
| `/allees_finies` | `std_msgs/Int32` | Allées terminées (stratégie bandes) |

**Notions mises en œuvre** : namespaces et topics relatifs, paramètres, messages personnalisés, launch dynamique (`OpaqueFunction`, `TimerAction`, `Shutdown`), comportement émergent sans chef, stigmergie (communication par une carte partagée), détection de panne par silence, réparation locale, partition de Voronoï, protocole expérimental reproductible (graines, médianes, min/max).

## Étape 2 : simulation 3D dans Gazebo

Les mêmes idées passent dans **Gazebo Harmonic**, avec de vrais capteurs et de vrais obstacles. Les robots ne connaissent plus leur position exacte ni celle des victimes : ils doivent les **mesurer**.

| | Étape 1 (turtlesim) | Étape 2 (Gazebo) |
|---|---|---|
| Robot | Tortue ponctuelle | Robot à 2 roues décrit en URDF/xacro, avec lidar 360° et caméra |
| Arène | 11 × 11 m vide | 10 × 10 m avec murs et 15 blocs de béton, **générée à partir d'une graine** |
| Position | Donnée par le simulateur | **Odométrie** des roues, ramenée dans un repère commun |
| Obstacles | Bords de l'arène connus | **Détectés au lidar** : le robot se tourne vers la direction la plus dégagée |
| Victimes | Trouvées à moins de 0,6 m | **Vues par la caméra** (couleur en HSV) ; la distance est mesurée par le lidar |
| Communication | Parfaite (ou simple filtre de portée) | **Nœud radio simulé** : portée limitée, pertes aléatoires, relais de proche en proche |

### Comment ça marche

```
             ┌──────────────────── un robot (namespace robotN) ────────────────────┐
odom ───────▶│ explorateur_gz : position globale ──▶ Cerveau (sans ROS) ──▶ cmd_vel │
scan ───────▶│                  direction libre    Lévy, répulsion, carte          │
radio/cases ▶│                                                                     │
camera ─────▶│ detecteur : tache orange (HSV) + distance lidar ──▶ /detections     │
             └─────────────────────────────────────────────────────────────────────┘
/cases_visitees ──▶ radio ──▶ /robotK/radio/cases (seulement les robots à portée)
/detections ──────▶ arbitre (vérité terrain du YAML) ──▶ /victimes_trouvees ──▶ base (CSV)
```

- **Un cerveau sans ROS** (`essaim_sar/cerveau.py`) : la marche de Lévy, la répulsion et la carte de couverture sont dans une classe Python pure. Le nœud ROS ne fait que traduire les capteurs en nombres et la décision en `Twist`. Le même cerveau pourra servir sur les vrais robots, et il se teste sans lancer de simulateur.
- **Un monde reproductible** : `generer_monde.py --graine 1` écrit le monde SDF et un fichier YAML avec la vraie position des victimes. Il indique aussi lesquelles sont cachées derrière un bloc vu depuis le centre (test de ligne de vue).
- **Plusieurs robots dans un seul monde** : chaque robot a son namespace, ses repères préfixés (`robotN/odom`, `robotN/base_link`), son pont ROS ↔ Gazebo et une transformation `world → robotN/odom` égale à sa position de départ. La configuration RViz est générée pour le nombre de robots demandé.
- **Une évaluation par vérité terrain** : les robots annoncent ce qu'ils croient voir. L'**arbitre** compare avec le YAML, valide les vraies victimes (qui passent du orange au vert dans Gazebo) et compte les **faux positifs**.
- **Une radio réaliste** : le nœud `radio` ne transmet un message qu'aux robots à portée, et en perd une partie. Avec `relais:=true`, un robot fait suivre **une seule fois** chaque case qu'il apprend : l'information traverse l'arène de robot en robot, sans tempête de messages.

### Premiers résultats

- **Détection** : dans Gazebo, la position estimée d'une victime (angle donné par la caméra, distance donnée par le lidar) est à environ **0,2 m** de la vraie. La tolérance de l'arbitre est de 0,6 m.
- **Mission complète** : 3 robots, mode caméra, monde de la graine 1 : **5 victimes sur 5 en 594 s**, avec **93 %** de l'arène couverte.

Les campagnes de mesures (portée radio, pertes, relais, nombre de robots) restent à faire. Une seule mission ne suffit pas à comparer des configurations.

### Lancer l'étape 2

Prérequis supplémentaires : `ros-jazzy-ros-gz`, `ros-jazzy-xacro` et `python3-opencv`.

```bash
cd ~/ros2_ws && colcon build --symlink-install && source install/setup.bash
ros2 launch essaim_gz essaim.launch.py n:=4 portee_radio:=2.0 relais:=true
```

| Argument | Défaut | Rôle |
|---|---|---|
| `n` | `3` | Nombre de robots |
| `monde` | `decombres_1.sdf` | Monde à charger (créé par `scripts/generer_monde.py --graine N`) |
| `gui` / `rviz` | `true` | Afficher Gazebo et RViz (`false` pour aller plus vite) |
| `mode` | `camera` | `camera` (détection réelle) ou `proximite` (victime trouvée à moins de 0,6 m) |
| `portee_camera` | `1.0` | Distance maximale de détection d'une victime, en mètres |
| `radio` | `true` | Passer par le nœud radio simulé |
| `portee_radio` | `3.0` | Portée radio en mètres (`0` = illimitée) |
| `perte` | `0.1` | Probabilité de perdre chaque message |
| `relais` | `false` | Faire suivre les cases apprises (multi-sauts) |

### Architecture de l'étape 2

```
src/
├── essaim_sar/essaim_sar/cerveau.py   # le cerveau sans ROS (Lévy, répulsion, carte)
└── essaim_gz/
    ├── urdf/explorateur.urdf.xacro    # le robot : roues, roulette, lidar, caméra, plugins Gazebo
    ├── scripts/generer_monde.py       # monde de décombres + YAML des victimes, à partir d'une graine
    ├── worlds/                        # mondes générés
    ├── essaim_gz/explorateur_gz.py    # un par robot : odométrie, évitement lidar, cerveau
    ├── essaim_gz/detecteur.py         # un par robot : vision HSV + lidar
    ├── essaim_gz/arbitre.py           # vérité terrain, faux positifs, recoloration des victimes
    ├── essaim_gz/radio.py             # portée, pertes, statistiques de transmission
    └── launch/essaim.launch.py        # Gazebo, N robots, ponts, repères, RViz, base
```

| Topic | Type | Rôle |
|---|---|---|
| `/robotN/odom`, `/robotN/scan`, `/robotN/camera` | `Odometry`, `LaserScan`, `Image` | Capteurs, venus de Gazebo par le pont |
| `/robotN/cmd_vel` | `geometry_msgs/Twist` | Commande des roues |
| `/robotN/pose` | `turtlesim/Pose` | Position globale (compatible avec l'étape 1) |
| `/cases_visitees` → `/robotN/radio/cases` | `mes_interfaces/CaseVisitee` | Carte partagée, filtrée par la radio |
| `/detections` | `mes_interfaces/Victime` | Ce que les robots croient avoir vu |
| `/world/decombres/material_color` | `ros_gz_interfaces/MaterialColor` | Victime validée → verte dans Gazebo |

**Notions mises en œuvre** : URDF/xacro, plugins Gazebo (diff-drive, lidar GPU, caméra), `ros_gz_bridge`, arbre TF multi-robots, odométrie et changement de repère, évitement d'obstacles réactif, vision par ordinateur (OpenCV, HSV, composantes connexes), fusion caméra–lidar, évaluation par vérité terrain, communication à portée limitée avec pertes, relais multi-sauts borné.

## Limites connues

- En mode `bandes` (étape 1), la coordination ignore la portée radio : tous les robots s'entendent.
- La grille de couverture (cases de 1 m) est grossière par rapport au rayon de détection (0,6 m).
- `turtlesim` ne simule ni obstacles, ni capteurs, ni dynamique réelle : c'est le rôle de l'étape 2.
- Dans Gazebo, seule la stratégie Lévy est portée pour l'instant (pas encore bandes ni frontière).
- L'évitement d'obstacles est réactif : un robot peut rester coincé dans un recoin entre deux blocs.
- La position vient de l'odométrie seule, qui dérive avec le temps (pas encore de SLAM).

## Suite du projet

1. **Gazebo (suite)** : campagnes de mesures (portée radio, pertes, relais), portage des stratégies bandes et frontière.
2. **Robots réels** : petits robots ESP32 avec micro-ROS, localisés par une caméra au plafond et des marqueurs ArUco.

## Autres paquets du dépôt

- `mon_robot` : exercices d'apprentissage de ROS 2 (publisher, subscriber, service, client, essaim de tortues avec comportements de Boids).
- `mes_interfaces` : messages et services personnalisés.

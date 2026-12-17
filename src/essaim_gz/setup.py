import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'essaim_gz'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.py')),
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*.xacro')),        
        (os.path.join('share', package_name, 'worlds'), glob('worlds/*.sdf') + glob('worlds/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='orso',
    maintainer_email='onegroni@free.fr',
    description='Essaim SAR dans Gazebo',
    license='MIT',
    tests_require=['pytest'],
            entry_points={'console_scripts': [
        'explorateur_gz = essaim_gz.explorateur_gz:main',
        'detecteur = essaim_gz.detecteur:main',
        'arbitre = essaim_gz.arbitre:main',
        'radio = essaim_gz.radio:main',
    ]},
)

[app]
title = Lecture de notes
package.name = pianonotes
package.domain = org.solfege
version = 0.2.0

source.dir = .
source.include_exts = py,png,otf,txt,wav
source.include_patterns = assets/*,assets/fonts/*,assets/sounds/*
source.exclude_dirs = tests,bin,.buildozer,.venv,android_src,recipes,docs,tools,__pycache__
source.exclude_patterns = p4a_hook.py

requirements = python3,kivy==2.3.1,pyjnius,android

icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/presplash.png
android.presplash_color = #F7F4EE
# Suit la rotation du téléphone (portée dans la longueur en paysage).
orientation = portrait, landscape, landscape-reverse
fullscreen = 0

# --- Android -------------------------------------------------------------
android.api = 35
android.minapi = 24
# arm64-v8a : tous les téléphones 64 bits (quasi tous depuis 2017).
# Ne pas ajouter armeabi-v7a : python-for-android casse alors son venv hôte
# (il relance `python -m venv` sur le venv du 1er passage, pip devient incohérent).
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True

# Notifications (Android 13+) et reprogrammation des rappels au démarrage.
android.permissions = POST_NOTIFICATIONS, RECEIVE_BOOT_COMPLETED

# Code Java du receiver de rappels, et hook qui le déclare dans le manifeste.
android.add_src = android_src
p4a.hook = p4a_hook.py
# Recette Kivy sans requests (voir recipes/kivy/__init__.py).
p4a.local_recipes = recipes
p4a.bootstrap = sdl2
# Version stable de python-for-android (la branche master est instable).
p4a.branch = v2026.05.09

[buildozer]
log_level = 2
warn_on_root = 1

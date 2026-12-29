[app]
title = Pianauta
package.name = pianonotes
package.domain = org.solfege
version = 0.6.0

source.dir = .
source.include_exts = py,png,otf,txt,wav,ogg,mxl,mscz,mpos,json
source.include_patterns = assets/*,assets/fonts/*,assets/sounds/*,assets/examples/*/*,assets/catalogue/*
source.exclude_dirs = tests,bin,.buildozer,.venv,android_src,recipes,docs,tools,omr_server,__pycache__
source.exclude_patterns = p4a_hook.py

# certifi : certificats racine pour HTTPS (lecteur de notes, serveur de conversion).
# numpy et opencv : lecture des photos de partitions (recette réduite dans recipes/opencv).
requirements = python3,kivy==2.3.1,pyjnius,android,certifi,numpy,opencv

icon.filename = %(source.dir)s/assets/icon.png
# Icône adaptative (Android 8+) : le téléphone découpe la forme. Sources : tools/icon_*.svg
icon.adaptive_foreground.filename = %(source.dir)s/assets/icon_fg.png
icon.adaptive_background.filename = %(source.dir)s/assets/icon_bg.png
presplash.filename = %(source.dir)s/assets/presplash.png
android.presplash_color = #F7F4EE
# Suit la rotation du téléphone (portée dans la longueur en paysage).
orientation = portrait, landscape, landscape-reverse
fullscreen = 0

# --- Android -------------------------------------------------------------
# 36 : exigé par Google Play pour une nouvelle appli.
android.api = 36
android.minapi = 24
# arm64-v8a : tous les téléphones 64 bits (quasi tous depuis 2017).
# Ne pas ajouter armeabi-v7a : python-for-android casse alors son venv hôte
# (il relance `python -m venv` sur le venv du 1er passage, pip devient incohérent).
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True

# Notifications (Android 13+) et reprogrammation des rappels au démarrage.
# INTERNET : téléchargement du lecteur de notes, serveur de conversion (omr_server/).
android.permissions = POST_NOTIFICATIONS, RECEIVE_BOOT_COMPLETED, INTERNET, RECORD_AUDIO

# Code Java du receiver de rappels, et hook qui le déclare dans le manifeste.
android.add_src = android_src
# Scanner de documents de Google (photos de partitions : recadrage, perspective), et
# ONNX Runtime, qui fait tourner les modèles du lecteur de notes (OnnxSession.java)
android.gradle_dependencies = com.google.android.gms:play-services-mlkit-document-scanner:16.0.0,com.microsoft.onnxruntime:onnxruntime-android:1.32.0
p4a.hook = p4a_hook.py
# Recette Kivy sans requests (voir recipes/kivy/__init__.py).
p4a.local_recipes = recipes
p4a.bootstrap = sdl2
# Version stable de python-for-android (la branche master est instable).
p4a.branch = v2026.05.09

[buildozer]
log_level = 2
warn_on_root = 1

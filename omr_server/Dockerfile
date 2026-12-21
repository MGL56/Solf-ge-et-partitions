# Serveur OMR : Audiveris (PDF → MusicXML) + MuseScore 3 (→ .mscz, audio .ogg).
# Banque de sons MuseScore_General HQ pour l'audio (meilleur piano que la version Lite).
FROM ubuntu:24.04

ARG AUDIVERIS_VERSION=5.11.0
# Mémoire Java d'Audiveris (8G par défaut dans son lanceur, trop pour un petit VPS).
# Prévoir environ 1 Go de plus pour le système et MuseScore.
ARG JAVA_XMX=3g
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    OMR_DATA=/data \
    QT_QPA_PLATFORM=offscreen

# Le paquet Audiveris est extrait sans son script d'installation, qui échoue
# en conteneur (il crée une entrée de menu de bureau). Ses dépendances sont
# installées à la main (liste « Depends » du paquet, sans xdg-utils).
# libgtk-3 : Audiveris l'interroge au démarrage (échelle HiDPI), même en batch.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl python3 python3-venv \
        musescore3 musescore-general-soundfont fonts-dejavu-core fontconfig \
        libasound2t64 libbsd0 libmd0 libx11-6 libxau6 libxcb1 libxdmcp6 libxext6 libxi6 \
        libxrender1 libxtst6 zlib1g libgtk-3-0t64 \
 && curl -fsSL -o /tmp/audiveris.deb \
        "https://github.com/Audiveris/audiveris/releases/download/${AUDIVERIS_VERSION}/Audiveris-${AUDIVERIS_VERSION}-ubuntu24.04-x86_64.deb" \
 && dpkg-deb -x /tmp/audiveris.deb / \
 && sed -i "s/^java-options=-Xmx.*/java-options=-Xmx${JAVA_XMX}/" /opt/audiveris/lib/app/Audiveris.cfg \
 && grep -q "Xmx${JAVA_XMX}" /opt/audiveris/lib/app/Audiveris.cfg \
 && rm -rf /tmp/audiveris.deb /var/lib/apt/lists/*

WORKDIR /srv
COPY requirements.txt .
RUN python3 -m venv /srv/venv && /srv/venv/bin/pip install --no-cache-dir -r requirements.txt
COPY app.py photo.py ./

RUN useradd --system --create-home --home-dir /home/omr omr \
 && mkdir -p /data && chown omr:omr /data
USER omr
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=5s CMD curl -fs http://localhost:8000/health || exit 1
# Un seul processus : la file de travaux est en mémoire (un travail à la fois).
CMD ["/srv/venv/bin/uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]

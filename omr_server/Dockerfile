# Serveur de lecture : homr (photos, PDF → MusicXML) + MuseScore 3 (→ .mscz, audio .ogg).
# Se construit depuis la racine du dépôt, car le lecteur est celui de l'appli :
#   docker build -f omr_server/Dockerfile -t omr-server .
# Marche sur x86_64 et sur ARM (Mac M1 et suivants), sans émulation.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OMR_DATA=/data \
    OMR_MODELS=/srv/models \
    QT_QPA_PLATFORM=offscreen

# Banque de sons MuseScore_General HQ : meilleur piano que la version Lite.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl python3 python3-venv \
        musescore3 musescore-general-soundfont fonts-dejavu-core fontconfig \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY omr_server/requirements.txt .
RUN python3 -m venv /srv/venv && /srv/venv/bin/pip install --no-cache-dir -r requirements.txt

COPY solfege/__init__.py solfege/
COPY solfege/core/__init__.py solfege/core/hairpins.py solfege/core/i18n.py \
     solfege/core/omr_client.py solfege/core/page_reader.py solfege/core/
# Modèles de homr (156 Mo à télécharger), vérifiés par leur empreinte.
RUN /srv/venv/bin/python -c "from solfege.core.page_reader import Models; Models('/srv/models').download()"
COPY solfege/vendor solfege/vendor
COPY omr_server/app.py omr_server/read_pages.py ./

RUN useradd --system --create-home --home-dir /home/omr omr \
 && mkdir -p /data && chown omr:omr /data
USER omr
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=5s CMD curl -fs http://localhost:8000/health || exit 1
# Un seul processus : la file de travaux est en mémoire (un travail à la fois).
CMD ["/srv/venv/bin/uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]

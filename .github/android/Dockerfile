# Image de compilation de l'APK : outils Android, Python et Kivy déjà compilés.
# Construite par .github/workflows/apk.yml quand la recette change, puis réutilisée :
# il ne reste qu'à empaqueter le code de l'appli.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 \
    PATH=/root/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    BUILDOZER_WARN_ON_ROOT=0 \
    APP_ANDROID_SKIP_UPDATE=True

RUN apt-get update && apt-get install -y --no-install-recommends \
        autoconf automake build-essential ca-certificates cmake curl git libffi-dev libltdl-dev \
        libssl-dev libtool openjdk-17-jdk-headless patch pkg-config python3 rsync unzip zip zlib1g-dev \
    && rm -rf /var/lib/apt/lists/* \
    && curl -LsSf https://astral.sh/uv/install.sh | sh \
    && uv tool install --python 3.12 buildozer==1.6.0 --with setuptools --with pip \
        --with "cython==0.29.37" --with-executables-from cython

# Le SDK, au même endroit et dans la même version que Buildozer. Les build-tools sont fixées :
# Buildozer prendrait la dernière, parfois une préversion introuvable (voir README).
RUN sdk=/root/.buildozer/android/platform/android-sdk && mkdir -p $sdk && cd $sdk \
    && curl -fsSLo t.zip https://dl.google.com/android/repository/commandlinetools-linux-6514223_latest.zip \
    && unzip -q t.zip && rm t.zip \
    && yes | tools/bin/sdkmanager --sdk_root=$sdk \
        "platform-tools" "platforms;android-35" "build-tools;35.0.0" > /dev/null \
    && test -x build-tools/35.0.0/aidl

# Première compilation complète. On n'en garde que les composants : ni le code de l'appli,
# ni l'APK, ni la clé de signature créée au passage (elle serait publique).
WORKDIR /app
COPY . /app
RUN export MAKEFLAGS=-j$(nproc) \
    && (./build_apk.sh > /tmp/build.log 2>&1 || { grep -v " = '" /tmp/build.log | tail -n 150; exit 1; }) \
    && ls bin/*.apk \
    && find . -mindepth 1 -maxdepth 1 ! -name .buildozer -exec rm -rf {} + \
    && rm -rf /tmp/build.log /root/.android/debug.keystore* /root/.cache .buildozer/android/app \
        /root/.buildozer/android/platform/*.zip

COPY .github/android/compile.sh /usr/local/bin/compile-apk
CMD ["compile-apk"]

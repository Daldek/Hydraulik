# syntax=docker/dockerfile:1
#
# Hydraulik recipe: a local Docker image with the Deltares D-Flow FM engine (Delft3D FM suite),
# compiled from Deltares' public source code (https://github.com/Deltares/Delft3D).
#
# This Dockerfile is Hydraulik code (MIT). The image it produces contains the Delft3D FM engines
# (D-Flow FM: AGPL-3.0-only; DIMR and other engines: GPL-3.0-only; utilities: LGPL-2.1) plus
# third-party runtime libraries under their own licences, see NOTES.txt. Hydraulik never builds,
# pulls or pushes this image by itself: the user starts the build (normally via build-dflowfm.sh).
#
# The build follows the Linux route documented at the pinned tag: doc/compiling_Linux.md,
# ci/dockerfiles/linux/{buildtools,third-party-libs}.Dockerfile (AlmaLinux 8 + Intel oneAPI 2024),
# run_conan.py/build.py with all Conan dependencies built from conan/recipes (the external-developer
# flow; Deltares' Nexus is not used) and CMake configuration "fm-suite".
#
#   docker build --target runtime -t hydraulik/dflowfm:dimrset_2027.01 .
#   docker run --rm --user "$(id -u):$(id -g)" -v "$PWD":/data hydraulik/dflowfm:dimrset_2027.01 \
#       dflowfm --autostartstop model.mdu
#   (under rootless Docker leave out --user; see NOTES.txt, Run convention)

ARG BASE_IMAGE=almalinux:8
ARG DELFT3D_TAG=DIMRset_2027.01
# Commit the tag must resolve to (checked after cloning); empty disables the check.
ARG DELFT3D_COMMIT=c77c3eb1dde3970919f759cb6e48fbcf60843239
ARG DELFT3D_REPO_URL=https://github.com/Deltares/Delft3D.git
ARG DELFT3D_CONFIGURATION=fm-suite
ARG INSTALL_PREFIX=/opt/delft3d
ARG JOBS=4

############################################################################################
# toolchain: compilers and build tools (what the tag's buildtools image provides).
# oneAPI 2024.2 matches the default Linux Conan profile of the tag (delft3d_alma8_intel_2024_v3).
# oneAPI 2025 is not an option: the PETSc used by D-Flow FM does not build with it
# (ci/dockerfiles/linux/README.md at the tag).
############################################################################################
FROM ${BASE_IMAGE} AS toolchain
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG ONEAPI_REPO_URL=https://yum.repos.intel.com/oneapi
ARG ONEAPI_GPG_KEY_URL=https://yum.repos.intel.com/intel-gpg-keys/GPG-PUB-KEY-INTEL-SW-PRODUCTS.PUB
ARG ONEAPI_COMMON_VARS_VERSION=2024.2.1
ARG ONEAPI_COMPILER_VERSION=2024.2.1
ARG ONEAPI_MKL_VERSION=2024.2.2
ARG ONEAPI_MPI_VERSION=2021.13.1
# CMake >= 3.30 is required by src/cmake/CMakeLists.txt; EL8 ships an older one.
ARG CMAKE_URL=https://github.com/Kitware/CMake/releases/download/v4.2.3/cmake-4.2.3-linux-x86_64.tar.gz
ARG CMAKE_SHA256=5bb505d5e0cca0480a330f7f27ccf52c2b8b5214c5bba97df08899f5ef650c23
ARG CONAN_VERSION=2.29.1

RUN --mount=type=cache,target=/var/cache/dnf,id=hydraulik-dnf-el8 <<'EOS'
set -euo pipefail
echo 'keepcache=1' >> /etc/dnf/dnf.conf
cat > /etc/yum.repos.d/oneAPI.repo <<REPO
[oneAPI]
name=Intel oneAPI
baseurl=${ONEAPI_REPO_URL}
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=${ONEAPI_GPG_KEY_URL}
REPO
dnf --assumeyes upgrade
dnf --assumeyes install dnf-plugins-core epel-release
dnf config-manager --set-enabled powertools
# gcc-toolset-14: C++ standard library used by icpx; patchelf (EPEL): RUNPATH fix-up at install.
dnf --assumeyes install \
    gcc-toolset-14 make m4 patch patchelf binutils diffutils findutils file which \
    tar gzip bzip2 xz unzip wget git perl-interpreter procps-ng python3.12 python3.12-pip
dnf --assumeyes install \
    "intel-oneapi-common-vars-${ONEAPI_COMMON_VARS_VERSION}" \
    "intel-oneapi-compiler-dpcpp-cpp-${ONEAPI_COMPILER_VERSION}" \
    "intel-oneapi-compiler-fortran-${ONEAPI_COMPILER_VERSION}" \
    "intel-oneapi-mkl-devel-${ONEAPI_MKL_VERSION}" \
    "intel-oneapi-mpi-devel-${ONEAPI_MPI_VERSION}"
EOS

RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
set -euo pipefail
archive="/var/cache/hydraulik-src/${CMAKE_URL##*/}"
if [[ ! -s $archive ]]; then
    curl --fail --silent --show-error --location --retry 5 --output "$archive.part" "$CMAKE_URL"
    mv "$archive.part" "$archive"
fi
echo "${CMAKE_SHA256}  ${archive}" | sha256sum --check --strict
mkdir -p /opt/cmake
tar --extract --file="$archive" --directory=/opt/cmake --strip-components=1
python3.12 -m venv /opt/venv
/opt/venv/bin/pip install --no-cache-dir "conan==${CONAN_VERSION}"
EOS

ENV PATH=/opt/venv/bin:/opt/cmake/bin:${PATH} \
    CONAN_HOME=/root/.conan2

# Environment for every compile step. setvars.sh is not written for errexit/nounset shells, so both
# are suspended while it is sourced and restored afterwards.
COPY --chmod=0644 <<'EOS' /opt/toolchain/env.sh
_hydraulik_opts=$-
set +eu
. /opt/intel/oneapi/setvars.sh --force > /dev/null
. /opt/rh/gcc-toolset-14/enable
export LD_LIBRARY_PATH="/usr/local/lib${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
export LIBRARY_PATH="/usr/local/lib${LIBRARY_PATH:+:${LIBRARY_PATH}}"
export PKG_CONFIG_PATH="/usr/local/lib/pkgconfig${PKG_CONFIG_PATH:+:${PKG_CONFIG_PATH}}"
export CMAKE_PREFIX_PATH="/usr/local${CMAKE_PREFIX_PATH:+:${CMAKE_PREFIX_PATH}}"
case $_hydraulik_opts in *e*) set -e ;; esac
case $_hydraulik_opts in *u*) set -u ;; esac
unset _hydraulik_opts
command -v ifx > /dev/null && command -v mpiifx > /dev/null || {
    echo "env.sh: Intel oneAPI compilers not found after setvars.sh" >&2
    return 1
}
EOS

# Helpers for the third-party library stages.
COPY --chmod=0644 <<'EOS' /opt/toolchain/lib.sh
# fetch URL DIR: download URL once (kept in a BuildKit cache mount) and unpack it into DIR.
fetch() {
    local url=$1 dir=$2 archive
    archive="/var/cache/hydraulik-src/$(printf '%s' "$url" | sha256sum | cut -c1-12)-${url##*/}"
    if [[ ! -s $archive ]]; then
        echo "fetch: $url"
        curl --fail --silent --show-error --location --retry 5 --retry-delay 15 \
            --output "$archive.part" "$url"
        mv "$archive.part" "$archive"
    fi
    mkdir -p "$dir"
    tar --extract --file="$archive" --directory="$dir" --strip-components=1
}

# keep_licenses NAME DIR [FILE...]: store the licence texts of a library under
# /usr/local/share/licenses/NAME (they end up in the final image).
keep_licenses() {
    local name=$1 dir=$2 file
    shift 2
    mkdir -p "/usr/local/share/licenses/$name"
    for file in "$dir"/LICENSE* "$dir"/LICENCE* "$dir"/COPYING* "$dir"/COPYRIGHT* "$dir"/NOTICE* "$@"; do
        if [[ -f $file ]]; then
            cp "$file" "/usr/local/share/licenses/$name/"
        fi
    done
    return 0
}
EOS

############################################################################################
# Third-party libraries that the tag still takes from its third-party-libs image instead of
# Conan. Versions, sources and options follow ci/dockerfiles/linux/third-party-libs.Dockerfile
# at the tag (INTEL_FORTRAN_COMPILER=ifx, DEBUG=0). Every library installs into /usr/local.
############################################################################################
FROM toolchain AS tpl-compression
ARG JOBS
ARG ZLIB_URL=https://github.com/madler/zlib/archive/refs/tags/v1.3.1.tar.gz
ARG ZSTD_URL=https://github.com/facebook/zstd/archive/refs/tags/v1.5.6.tar.gz
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
export CC=icx CXX=icpx CFLAGS=-O3 CXXFLAGS=-O3
work=$(mktemp -d)
fetch "$ZLIB_URL" "$work/zlib"
cd "$work/zlib"
./configure --prefix=/usr/local
make --jobs="$JOBS"
make install
keep_licenses zlib "$work/zlib"
fetch "$ZSTD_URL" "$work/zstd"
cd "$work/zstd"
make --jobs="$JOBS"
make install PREFIX=/usr/local
keep_licenses zstd "$work/zstd"
cd /
rm -rf "$work"
EOS

FROM toolchain AS tpl-uuid
ARG JOBS
ARG UTIL_LINUX_URL=https://mirrors.edge.kernel.org/pub/linux/utils/util-linux/v2.40/util-linux-2.40.2.tar.gz
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
work=$(mktemp -d)
fetch "$UTIL_LINUX_URL" "$work/util-linux"
cd "$work/util-linux"
CC=icx CFLAGS=-O3 ./configure --prefix=/usr/local --disable-all-programs --enable-libuuid
make --jobs="$JOBS"
make install
keep_licenses libuuid "$work/util-linux" "$work/util-linux/libuuid/COPYING"
cd /
rm -rf "$work"
EOS

FROM toolchain AS tpl-metis
ARG JOBS
ARG GKLIB_URL=https://github.com/KarypisLab/GKlib/archive/6e7951358fd896e2abed7887196b6871aac9f2f8.tar.gz
ARG METIS_URL=https://github.com/KarypisLab/METIS/archive/a6e6a2cfa92f93a3ee2971ebc9ddfc3b0b581ab2.tar.gz
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
work=$(mktemp -d)
fetch "$GKLIB_URL" "$work/GKlib"
cd "$work/GKlib"
make config prefix=/usr/local cc=icx
make --jobs="$JOBS"
make install
keep_licenses GKlib "$work/GKlib"
fetch "$METIS_URL" "$work/METIS"
cd "$work/METIS"
make config prefix=/usr/local gklib_path=/usr/local cc=icx shared=1
make --jobs="$JOBS"
make install
keep_licenses METIS "$work/METIS"
cd /
rm -rf "$work"
EOS

FROM toolchain AS tpl-xerces
ARG JOBS
ARG XERCES_C_URL=https://github.com/apache/xerces-c/archive/refs/tags/v3.2.5.tar.gz
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
work=$(mktemp -d)
fetch "$XERCES_C_URL" "$work/xerces-c"
cmake -S "$work/xerces-c" -B "$work/xerces-c/build" \
    -D CMAKE_C_COMPILER=icx -D CMAKE_CXX_COMPILER=icpx \
    -D CMAKE_C_FLAGS="-O3 -DNDEBUG -fPIC" -D CMAKE_CXX_FLAGS="-O3 -DNDEBUG -fPIC" \
    -D CMAKE_BUILD_TYPE=Release -D CMAKE_INSTALL_PREFIX=/usr/local -D CMAKE_INSTALL_LIBDIR=lib
cmake --build "$work/xerces-c/build" --parallel "$JOBS"
cmake --install "$work/xerces-c/build"
keep_licenses xerces-c "$work/xerces-c"
rm -rf "$work"
EOS

FROM toolchain AS tpl-hdf5
ARG JOBS
ARG HDF5_URL=https://github.com/HDFGroup/hdf5/archive/refs/tags/hdf5-1_14_2.tar.gz
COPY --from=tpl-compression --link /usr/local/ /usr/local/
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
work=$(mktemp -d)
fetch "$HDF5_URL" "$work/hdf5"
cd "$work/hdf5"
./configure CC=mpiicx CXX=mpiicpx FC=mpiifx \
    --prefix=/usr/local --enable-build-mode=production --enable-fortran --enable-parallel \
    --disable-szlib --with-zlib=/usr/local/include,/usr/local/lib
make --jobs="$JOBS"
make install
keep_licenses hdf5 "$work/hdf5"
cd /
rm -rf "$work"
EOS

FROM toolchain AS tpl-netcdf
ARG JOBS
ARG NETCDF_C_URL=https://github.com/Unidata/netcdf-c/archive/refs/tags/v4.9.2.tar.gz
ARG NETCDF_FORTRAN_URL=https://github.com/Unidata/netcdf-fortran/archive/refs/tags/v4.6.1.tar.gz
COPY --from=tpl-hdf5 --link /usr/local/ /usr/local/
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
work=$(mktemp -d)
fetch "$NETCDF_C_URL" "$work/netcdf-c"
cmake -S "$work/netcdf-c" -B "$work/netcdf-c/build" \
    -D CMAKE_C_COMPILER=mpiicx -D CMAKE_CXX_COMPILER=mpiicpx -D CMAKE_BUILD_TYPE=Release \
    -D CMAKE_INSTALL_PREFIX=/usr/local -D CMAKE_INSTALL_LIBDIR=lib \
    -D ENABLE_PARALLEL4=ON -D NETCDF_ENABLE_FILTER_SZIP=OFF -D ENABLE_DAP=OFF \
    -D BUILD_UTILITIES=OFF -D ENABLE_TESTS=OFF -D ENABLE_BYTERANGE=OFF
cmake --build "$work/netcdf-c/build" --parallel "$JOBS"
cmake --install "$work/netcdf-c/build"
keep_licenses netcdf-c "$work/netcdf-c"
fetch "$NETCDF_FORTRAN_URL" "$work/netcdf-fortran"
cd "$work/netcdf-fortran"
export HDF5_PLUGIN_PATH=/usr/local/lib
flags="-O3 -DNDEBUG -mcmodel=large"
./configure CC=mpiicx CXX=mpiicpx FC=mpiifx F90=mpiifx F77=mpiifx \
    CFLAGS="$flags" CXXFLAGS="$flags" CPPFLAGS="$flags" \
    FCFLAGS="$flags" FFLAGS="$flags" F77FLAGS="$flags" F90FLAGS="$flags" \
    --prefix=/usr/local --enable-large-file-tests --with-pic
make --jobs="$JOBS"
make install
keep_licenses netcdf-fortran "$work/netcdf-fortran"
cd /
rm -rf "$work"
EOS

# ESMF is not linked by the engines; its tools (ESMF_RegridWeightGen) are used by D-Waves.
FROM toolchain AS tpl-esmf
ARG JOBS
ARG ESMF_URL=https://github.com/esmf-org/esmf/archive/refs/tags/v8.9.1.tar.gz
COPY --from=tpl-netcdf --link /usr/local/ /usr/local/
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
work=$(mktemp -d)
fetch "$ESMF_URL" "$work/esmf"
export ESMF_DIR="$work/esmf" ESMF_COMM=mpiuni ESMF_COMPILER=intel
export ESMF_C=icx ESMF_CXX=icpx ESMF_F90=ifx ESMF_CXXSTD=sysdefault ESMF_BOPT=O ESMF_OPTLEVEL=2
export ESMF_NETCDF=split ESMF_NETCDF_INCLUDE=/usr/local/include ESMF_NETCDF_LIBPATH=/usr/local/lib
export ESMF_INSTALL_PREFIX=/usr/local ESMF_INSTALL_BINDIR=bin ESMF_INSTALL_LIBDIR=lib
export ESMF_INSTALL_HEADERDIR=include ESMF_INSTALL_MODDIR=include ESMF_INSTALL_DOCDIR=doc
cd "$ESMF_DIR"
make --jobs="$JOBS"
make install
keep_licenses esmf "$work/esmf"
cd /
rm -rf "$work"
EOS

FROM toolchain AS tpl-pugixml
ARG JOBS
ARG PUGIXML_URL=https://github.com/zeux/pugixml/releases/download/v1.15/pugixml-1.15.tar.gz
RUN --mount=type=cache,target=/var/cache/hydraulik-src,id=hydraulik-src <<'EOS'
. /opt/toolchain/env.sh
. /opt/toolchain/lib.sh
set -euo pipefail
work=$(mktemp -d)
fetch "$PUGIXML_URL" "$work/pugixml"
cmake -S "$work/pugixml" -B "$work/pugixml/build" \
    -D CMAKE_BUILD_TYPE=Release -D BUILD_SHARED_LIBS=ON \
    -D CMAKE_INSTALL_PREFIX=/usr/local -D CMAKE_INSTALL_LIBDIR=lib
cmake --build "$work/pugixml/build" --parallel "$JOBS"
cmake --install "$work/pugixml/build"
keep_licenses pugixml "$work/pugixml"
rm -rf "$work"
EOS

FROM toolchain AS thirdparty
COPY --from=tpl-uuid --link /usr/local/ /usr/local/
COPY --from=tpl-metis --link /usr/local/ /usr/local/
COPY --from=tpl-xerces --link /usr/local/ /usr/local/
COPY --from=tpl-esmf --link /usr/local/ /usr/local/
COPY --from=tpl-pugixml --link /usr/local/ /usr/local/

############################################################################################
# build: Delft3D source at the tag, Conan dependencies built locally, CMake fm-suite, install.
############################################################################################
FROM thirdparty AS build
ARG DELFT3D_TAG
ARG DELFT3D_COMMIT
ARG DELFT3D_REPO_URL
ARG DELFT3D_CONFIGURATION
ARG INSTALL_PREFIX
ARG JOBS

RUN <<'EOS'
set -euo pipefail
git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$DELFT3D_TAG" "$DELFT3D_REPO_URL" /src/delft3d
commit=$(git -C /src/delft3d rev-parse HEAD)
echo "Delft3D ${DELFT3D_TAG} -> ${commit}"
if [[ -n $DELFT3D_COMMIT && $commit != "$DELFT3D_COMMIT" ]]; then
    echo "error: ${DELFT3D_TAG} resolves to ${commit}, expected ${DELFT3D_COMMIT}" >&2
    exit 1
fi
# Build stamp written the way Deltares' CI does it, so that "dflowfm --version" reports the
# commit as build number and the tag as "Source:" instead of "Unknown".
printf '#define BUILD_NR "%s"\n#define BRANCH "%s"\n' "$commit" "$DELFT3D_TAG" \
    > /src/delft3d/src/version_includes/checkout_info.h
EOS

# The Conan cache and the CMake build tree live in cache mounts, so an interrupted build resumes
# with the dependencies that were already compiled.
RUN --mount=type=cache,target=/root/.conan2,id=hydraulik-conan2-el8-oneapi2024 \
    --mount=type=cache,target=/src/delft3d/build,id=hydraulik-build-${DELFT3D_TAG}-${DELFT3D_CONFIGURATION} \
    <<'EOS'
. /opt/toolchain/env.sh
set -euo pipefail
# Compilers of the Delft3D CMake project, as exported by the tag's third-party-libs image.
export CC=mpiicx CXX=mpicxx FC=mpiifx
cd /src/delft3d
python run_conan.py initialize external --ci
printf '\ntools.build:jobs=%s\n' "$JOBS" >> "$(conan config home)/global.conf"
# Conan install (missing packages are built from conan/recipes) and CMake configure.
python build.py --config "$DELFT3D_CONFIGURATION" --build-type Release \
    --build-dir /src/delft3d/build --install-dir "$INSTALL_PREFIX" \
    --keep-build --ci --build-dependencies
cmake --build /src/delft3d/build --parallel "$JOBS"
cmake --install /src/delft3d/build
# Licence texts of the Conan packages used by this build.
found=0
for data in /src/delft3d/build/conan/generators/*-data.cmake; do
    [[ -f $data ]] || continue
    while read -r name folder; do
        if [[ -d $folder/licenses ]]; then
            mkdir -p "$INSTALL_PREFIX/share/licenses/conan/$name"
            cp -r "$folder/licenses/." "$INSTALL_PREFIX/share/licenses/conan/$name/"
            found=1
        fi
    done < <(sed -n 's/^[[:space:]]*set(\([^ ]*\)_PACKAGE_FOLDER_RELEASE "\([^"]*\)")[[:space:]]*$/\1 \2/p' "$data")
done
if [[ $found == 0 ]]; then
    echo "warning: no Conan licence folders found" >&2
fi
# Keep the binary packages for the next build, drop sources and build trees.
conan cache clean '*' || echo "warning: conan cache clean failed" >&2
EOS

RUN <<'EOS'
set -euo pipefail
if [[ $DELFT3D_CONFIGURATION == fm-suite ]]; then
    # Deltares' release clean-up of an fm-suite ("dimrset") installation, run from the tag as-is.
    mkdir /tmp/collect
    mv "$INSTALL_PREFIX" /tmp/collect/lnx64
    python /src/delft3d/src/scripts_lgpl/artifacts_cleaner.py --product dimrset --root /tmp/collect
    mv /tmp/collect/lnx64 "$INSTALL_PREFIX"
    rmdir /tmp/collect
fi
# install_linux_libs copies every library that ldd reports, including the C and GCC runtime
# of the build image. Those must come from the run image (they belong to its dynamic loader).
cd "$INSTALL_PREFIX/lib"
rm -f -- ld-linux*.so* libc.so.* libm.so.* libmvec.so.* libdl.so.* librt.so.* libpthread.so.* \
    libresolv.so.* libutil.so.* libnsl.so.* libanl.so.* libBrokenLocale.so.* libcrypt.so.* \
    libgcc_s.so.* libstdc++.so.*
chmod a+x "$INSTALL_PREFIX"/bin/*
# Licence texts of the /usr/local libraries and of Intel oneAPI (its runtime libraries are in lib/).
mkdir -p "$INSTALL_PREFIX/share/licenses/intel-oneapi"
cp -r /usr/local/share/licenses "$INSTALL_PREFIX/share/licenses/third-party-libs"
while read -r dir; do
    cp -r --parents "$dir" "$INSTALL_PREFIX/share/licenses/intel-oneapi/"
done < <(find /opt/intel/oneapi -maxdepth 5 -type d -iname licensing)
mkdir -p "$INSTALL_PREFIX/share/hydraulik"
cat > "$INSTALL_PREFIX/share/hydraulik/BUILD-INFO.txt" <<INFO
Delft3D repository : ${DELFT3D_REPO_URL}
Delft3D tag        : ${DELFT3D_TAG}
Delft3D commit     : $(git -C /src/delft3d rev-parse HEAD)
CMake configuration: ${DELFT3D_CONFIGURATION} (Release)
Toolchain          : $(. /etc/os-release && echo "$PRETTY_NAME"), Intel oneAPI $(ls /opt/intel/oneapi/compiler | grep -v latest | tr '\n' ' ')
Conan dependencies : built locally from conan/recipes at the tag (no Deltares Nexus)
Built              : $(date -u +%Y-%m-%dT%H:%M:%SZ)
Recipe             : Hydraulik (MIT), see recipe/ next to this file
INFO
EOS

############################################################################################
# runtime: the run image, with only the installed engine and its runtime libraries.
############################################################################################
FROM ${BASE_IMAGE} AS runtime
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG DELFT3D_TAG
ARG DELFT3D_COMMIT
ARG DELFT3D_REPO_URL
ARG DELFT3D_CONFIGURATION
ARG INSTALL_PREFIX

# libgomp: the one extra runtime package Deltares' own run image adds for the engines.
RUN dnf --assumeyes upgrade \
    && dnf --assumeyes install libgomp \
    && dnf clean all \
    && rm -rf /var/cache/dnf

COPY --from=build --link ${INSTALL_PREFIX}/ ${INSTALL_PREFIX}/
COPY --link Dockerfile NOTES.txt build-dflowfm.sh ${INSTALL_PREFIX}/share/hydraulik/recipe/

# Deltares' run scripts start the engines after "ulimit -s unlimited"; do the same for any command.
COPY --chmod=0755 <<'EOS' /usr/local/bin/hydraulik-entrypoint
#!/bin/bash
ulimit -s unlimited 2> /dev/null || ulimit -s "$(ulimit -H -s)" 2> /dev/null || true
exec "$@"
EOS

ENV PATH=${INSTALL_PREFIX}/bin:${PATH} \
    PROC_DEF_DIR=${INSTALL_PREFIX}/share/delft3d \
    OMP_NUM_THREADS=1

# Fail here rather than at the first model run if a shared library is missing.
RUN <<'EOS'
set -euo pipefail
status=0
for file in "$INSTALL_PREFIX"/bin/* "$INSTALL_PREFIX"/lib/libdflowfm.so "$INSTALL_PREFIX"/lib/libdimr.so; do
    [[ -f $file ]] || continue
    # ldd exits non-zero for scripts; only its "not found" lines matter.
    if unresolved=$(grep 'not found' <<< "$(ldd "$file" 2>&1 || true)"); then
        echo "error: unresolved libraries in $file:" >&2
        echo "$unresolved" >&2
        status=1
    fi
done
if [[ $status != 0 ]]; then
    exit 1
fi
cd /tmp
dflowfm --version | tee "$INSTALL_PREFIX/share/hydraulik/dflowfm-version.txt"
grep -q 'D-Flow FM Version' "$INSTALL_PREFIX/share/hydraulik/dflowfm-version.txt"
EOS

ARG BUILD_DATE=
LABEL org.opencontainers.image.title="D-Flow FM (Delft3D FM suite) ${DELFT3D_TAG}" \
      org.opencontainers.image.description="Deltares Delft3D FM engines (dflowfm, dimr, ...) built from source with the Hydraulik recipe; not an official Deltares image" \
      org.opencontainers.image.version="${DELFT3D_TAG}" \
      org.opencontainers.image.revision="${DELFT3D_COMMIT}" \
      org.opencontainers.image.source="${DELFT3D_REPO_URL}" \
      org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      nl.deltares.delft3d.tag="${DELFT3D_TAG}" \
      nl.deltares.delft3d.commit="${DELFT3D_COMMIT}" \
      nl.deltares.delft3d.configuration="${DELFT3D_CONFIGURATION}"

WORKDIR /data
ENTRYPOINT ["/usr/local/bin/hydraulik-entrypoint"]
CMD ["dflowfm", "--version"]

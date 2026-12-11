#!/usr/bin/env bash
# build-dflowfm.sh: build a local Docker image with the Deltares D-Flow FM engine (Delft3D FM
# suite) from Deltares' public source code, using the Dockerfile next to this script.
#
# Part of Hydraulik (MIT). The engine compiled by it is AGPL-3.0-only (see NOTES.txt).
# Hydraulik never bundles, installs or downloads an engine by itself: the user runs this script.
# It never pushes an image; the only images it pulls are the base images named in the
# Dockerfile, and only during a real build.

set -euo pipefail

readonly DEFAULT_TAG="DIMRset_2027.01"
readonly DELFT3D_REPO_URL="https://github.com/Deltares/Delft3D.git"
readonly MIN_FREE_DISK_GB=25
readonly MIN_RAM_GB=8
readonly RECOMMENDED_RAM_GB=16

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
readonly script_dir
readonly dockerfile="$script_dir/Dockerfile"

# Commits of tags this recipe was prepared for (git ls-remote, 2026-12-10). Other tags are
# resolved with git ls-remote at build time.
known_commit() {
    case $1 in
        DIMRset_2027.01) echo c77c3eb1dde3970919f759cb6e48fbcf60843239 ;;
        *) return 1 ;;
    esac
}

die() {
    echo "error: $*" >&2
    exit 1
}

warn() {
    echo "warning: $*" >&2
}

cpu_count() {
    getconf _NPROCESSORS_ONLN 2> /dev/null || echo 1
}

# Total RAM in GiB (0 if unknown).
ram_gib() {
    local key value unit
    while read -r key value unit; do
        if [[ $key == MemTotal: ]]; then
            echo $((value / 1024 / 1024))
            return
        fi
    done < /proc/meminfo 2> /dev/null || true
    echo 0
}

# One compile job per CPU, but at most one per 3 GiB of RAM (large Fortran units under ifx).
default_jobs() {
    local cpus ram jobs
    cpus=$(cpu_count)
    ram=$(ram_gib)
    jobs=$cpus
    if ((ram > 0 && ram / 3 < jobs)); then
        jobs=$((ram / 3))
    fi
    ((jobs >= 1)) || jobs=1
    echo "$jobs"
}

usage() {
    cat << EOF
Usage: ${0##*/} [--tag TAG] [--image NAME] [--jobs N] [--check] [--help]

Build a local Docker image with the Deltares D-Flow FM engine (Delft3D FM suite, CMake
configuration fm-suite) from the public source code of github.com/Deltares/Delft3D.

Options:
  --tag TAG      Delft3D release tag to build (default: $DEFAULT_TAG)
  --image NAME   name[:tag] of the resulting local image
                 (default: hydraulik/dflowfm:<TAG in lower case>)
  --jobs N       parallel compile jobs (default: min(CPUs, RAM in GiB / 3); here $(default_jobs))
  --check        print every step (sources, docker commands, disk and time estimates) and
                 exit without executing anything; alias: --dry-run
  -h, --help     show this help and exit

Needs Docker with BuildKit, at least $MIN_FREE_DISK_GB GB free disk in Docker's data root and
typically 3-5 hours on 8 cores. Nothing is pushed anywhere. See NOTES.txt next to this script.
EOF
}

tag=$DEFAULT_TAG
image=
jobs=
check=0

while (($#)); do
    case $1 in
        --tag)
            (($# >= 2)) || die "--tag needs a value"
            tag=$2
            shift 2
            ;;
        --tag=*)
            tag=${1#*=}
            shift
            ;;
        --image)
            (($# >= 2)) || die "--image needs a value"
            image=$2
            shift 2
            ;;
        --image=*)
            image=${1#*=}
            shift
            ;;
        --jobs)
            (($# >= 2)) || die "--jobs needs a value"
            jobs=$2
            shift 2
            ;;
        --jobs=*)
            jobs=${1#*=}
            shift
            ;;
        --check | --dry-run)
            check=1
            shift
            ;;
        -h | --help)
            usage
            exit 0
            ;;
        *)
            die "unknown option: $1 (see --help)"
            ;;
    esac
done

[[ $tag =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || die "invalid tag: '$tag'"
if [[ -z $image ]]; then
    # tr, not ${tag,,}: macOS ships bash 3.2
    image="hydraulik/dflowfm:$(tr '[:upper:]' '[:lower:]' <<< "$tag")"
fi
[[ $image =~ ^[a-z0-9][a-z0-9._/:-]*$ ]] || die "invalid image name: '$image' (lower case, no spaces)"
if [[ -z $jobs ]]; then
    jobs=$(default_jobs)
fi
[[ $jobs =~ ^[1-9][0-9]*$ ]] || die "--jobs must be a positive integer, got '$jobs'"
[[ -f $dockerfile ]] || die "Dockerfile not found next to this script: $dockerfile"

if commit=$(known_commit "$tag"); then
    commit_note="pinned in this script; checked again after cloning"
else
    commit=
    commit_note="resolved at build time with: git ls-remote --tags $DELFT3D_REPO_URL refs/tags/$tag 'refs/tags/$tag^{}'"
fi

log_file="$PWD/dflowfm-build-${tag}.log"

# Render a command for display; arguments with shell metacharacters are single-quoted.
show() {
    local arg line=""
    for arg in "$@"; do
        if [[ $arg =~ ^[A-Za-z0-9_./:=@%+,-]+$ ]]; then
            line+=" $arg"
        else
            line+=" '${arg//\'/\'\\\'\'}'"
        fi
    done
    echo "   $line"
}

readonly run_example='docker run --rm --user "$(id -u):$(id -g)" -v /path/to/model:/data IMAGE dflowfm --autostartstop model.mdu'

build_command() {
    local commit_arg=$1 date_arg=$2
    build_cmd=(docker build --progress=plain
        --file "$dockerfile"
        --target runtime
        --build-arg "DELFT3D_TAG=$tag"
        --build-arg "DELFT3D_COMMIT=$commit_arg"
        --build-arg "JOBS=$jobs"
        --build-arg "BUILD_DATE=$date_arg"
        --tag "$image"
        "$script_dir")
}

print_plan() {
    local mode=$1
    local ram cpus
    ram=$(ram_gib)
    cpus=$(cpu_count)
    echo "D-Flow FM image build ($mode)"
    echo "  Delft3D source : $DELFT3D_REPO_URL, tag $tag"
    echo "  Commit         : ${commit:-<to be resolved>} ($commit_note)"
    echo "  Configuration  : fm-suite, CMake Release, install prefix /opt/delft3d"
    echo "  Image          : $image (local only, never pushed)"
    echo "  Parallel jobs  : $jobs (this machine: $cpus CPUs, ${ram} GiB RAM)"
    echo "  Build log      : $log_file"
    echo
    echo "Step 1. Preflight checks:"
    echo "    docker and its daemon reachable; BuildKit available (docker buildx version)"
    echo "    >= $MIN_FREE_DISK_GB GB free in Docker's data root (docker info --format '{{.DockerRootDir}}')"
    echo "    >= $MIN_RAM_GB GiB RAM (recommended $RECOMMENDED_RAM_GB GiB)"
    echo "Step 2. Resolve the commit of $tag: ${commit:-git ls-remote (see above)}"
    echo "Step 3. docker build (pulls the base images if missing: docker/dockerfile:1, almalinux:8):"
    build_command "${commit:-<resolved commit>}" "<build time, UTC>"
    show "${build_cmd[@]}"
    echo "    Output goes to the terminal and to the build log above."
    echo "    Sources fetched inside the build (every *_URL in the Dockerfile):"
    sed -n 's/^ARG \([A-Z0-9_]*_URL\)=\(.*\)$/      \2/p' "$dockerfile"
    echo "    Build steps, all inside docker build, without Hydraulik involvement:"
    echo "      a. toolchain: dnf (AlmaLinux 8 + EPEL 8 + PowerTools), Intel oneAPI 2024.2 from"
    echo "         yum.repos.intel.com (icx/icpx/ifx 2024.2.1, MKL 2024.2.2, MPI 2021.13.1),"
    echo "         gcc-toolset-14, CMake 4.2.3 (sha256-checked), Python 3.12 + Conan 2.29.1 (PyPI)"
    echo "      b. third-party libraries into /usr/local: zlib, zstd, libuuid, GKlib/METIS, xerces-c,"
    echo "         HDF5 (parallel), netCDF-C/Fortran, ESMF, pugixml (as the tag's third-party-libs image)"
    echo "      c. git clone --depth 1 --branch $tag $DELFT3D_REPO_URL, commit check,"
    echo "         build stamp in src/version_includes/checkout_info.h (BUILD_NR=commit, BRANCH=tag)"
    echo "      d. python run_conan.py initialize external --ci   (no Deltares Nexus remotes)"
    echo "         python build.py --config fm-suite --build-type Release --keep-build --ci --build-dependencies"
    echo "         Conan builds every dependency from conan/recipes: zlib, hdf5, netcdf, netcdf-fortran,"
    echo "         libtiff, proj, gdal, expat, petsc, triangle, boost, eigen, libxml2, precice, gtest, ..."
    echo "         (sources from GitHub, zlib.net, archives.boost.io, download.osgeo.org, download.gnome.org,"
    echo "         sqlite.org, gitlab.com, cmake.org, web.cels.anl.gov; triangle: blob-less sparse clone"
    echo "         of $DELFT3D_REPO_URL)"
    echo "      e. cmake --build build --parallel $jobs; cmake --install build"
    echo "      f. Deltares' artifacts_cleaner.py --product dimrset; C/GCC runtime copies removed;"
    echo "         licence texts collected under /opt/delft3d/share/licenses"
    echo "      g. runtime stage: almalinux:8 + libgomp + /opt/delft3d; ldd check; dflowfm --version"
    echo "Step 4. Smoke test of the new image:"
    show docker run --rm "$image" dflowfm --version
    echo
    echo "Estimates: >= $MIN_FREE_DISK_GB GB free disk (peak ~25-35 GB incl. BuildKit cache; final image"
    echo "  ~1.5-2.5 GB); ~4-6 GB downloaded; 3-5 h with 8 jobs and 16 GiB RAM, 6-10 h with 4 jobs."
    echo "  Re-runs reuse the BuildKit cache (keep --jobs unchanged); reclaim space with 'docker builder prune'."
    echo
    echo "Run a model afterwards (model directory mounted at /data):"
    echo "    ${run_example/IMAGE/$image}"
    echo "  Rootless Docker: leave out --user (see NOTES.txt, Run convention)."
    echo "  Results: /path/to/model/DFM_OUTPUT_model/model_map.nc, model_his.nc, model.dia"
}

if ((check)); then
    print_plan "dry run: nothing is executed"
    exit 0
fi

# The build log goes to the current directory; the recipe directory (inside the installed
# Hydraulik package) is never written to.
if [[ $PWD -ef $script_dir ]]; then
    die "run this script from another directory: the build log goes to the current directory, not into the recipe ($script_dir)"
fi

if [[ $tag != "$DEFAULT_TAG" ]]; then
    warn "the toolchain pins in the Dockerfile were taken from $DEFAULT_TAG; $tag may need other versions"
fi

print_plan "starting"
echo

echo "== Step 1. Preflight checks"
command -v docker > /dev/null || die "docker not found in PATH"
docker info --format '{{.ServerVersion}}' > /dev/null 2>&1 || die "the Docker daemon is not reachable (is it running, may this user use it?)"
if ! docker buildx version > /dev/null 2>&1; then
    warn "docker buildx not found; falling back to DOCKER_BUILDKIT=1 (the Dockerfile needs BuildKit)"
    export DOCKER_BUILDKIT=1
fi
docker_root=$(docker info --format '{{.DockerRootDir}}' 2> /dev/null || true)
free_kb=
if [[ -n $docker_root ]]; then
    free_kb=$(df -Pk -- "$docker_root" 2> /dev/null | awk 'NR == 2 {print $4}' || true)
fi
if [[ $free_kb =~ ^[0-9]+$ ]]; then
    free_gb=$((free_kb / 1024 / 1024))
    if ((free_gb < MIN_FREE_DISK_GB)); then
        die "only ${free_gb} GB free under $docker_root; the build needs at least ${MIN_FREE_DISK_GB} GB"
    fi
    echo "free disk under $docker_root: ${free_gb} GB"
else
    warn "could not measure free disk space in Docker's data root; make sure ${MIN_FREE_DISK_GB} GB are free"
fi
ram=$(ram_gib)
if ((ram > 0 && ram < MIN_RAM_GB)); then
    warn "only ${ram} GiB RAM; the build may run out of memory (try --jobs 1)"
fi

echo "== Step 2. Resolve the commit of $tag"
if [[ -z $commit ]]; then
    command -v git > /dev/null || die "git is needed to resolve tag $tag"
    refs=$(git ls-remote --tags "$DELFT3D_REPO_URL" "refs/tags/$tag" "refs/tags/$tag^{}") ||
        die "git ls-remote failed for $DELFT3D_REPO_URL"
    commit=$(awk -v ref="refs/tags/$tag^{}" '$2 == ref {print $1}' <<< "$refs")
    if [[ -z $commit ]]; then
        commit=$(awk -v ref="refs/tags/$tag" '$2 == ref {print $1}' <<< "$refs")
    fi
    [[ -n $commit ]] || die "tag $tag not found in $DELFT3D_REPO_URL"
fi
echo "$tag -> $commit"

echo "== Step 3. docker build"
build_command "$commit" "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
show "${build_cmd[@]}"
"${build_cmd[@]}" 2>&1 | tee "$log_file"

echo "== Step 4. Smoke test"
docker run --rm "$image" dflowfm --version

echo
echo "Built $image (Delft3D $tag, commit $commit). Run a model with:"
echo "    ${run_example/IMAGE/$image}"
echo "Rootless Docker: leave out --user (see NOTES.txt, Run convention)."

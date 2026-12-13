#!/usr/bin/env bash
# build-sfincs.sh: build the Deltares SFINCS engine natively from its public GPL-3.0 source
# code, with OpenMP and the shared library, into an install prefix: PREFIX/bin/sfincs (the
# executable of "hydraulik model run") and PREFIX/lib/libsfincs.so (the library of
# "hydraulik model couple", found beside the executable).
#
# Part of Hydraulik (MIT). The engine compiled by it is GPL-3.0 (see NOTES.txt). Hydraulik
# never bundles, installs or downloads an engine by itself and runs no ready-made SFINCS
# image or binary (ADR-0019): the user runs this script. It downloads only the two sources
# named below (SFINCS and netCDF-Fortran), and only during a real build.

set -euo pipefail

readonly DEFAULT_TAG="v2.4.1"
readonly SFINCS_REPO_URL="https://github.com/Deltares/SFINCS.git"
readonly NETCDF_FORTRAN_VERSION="4.6.1"
readonly NETCDF_FORTRAN_URL="https://github.com/Unidata/netcdf-fortran/archive/refs/tags/v${NETCDF_FORTRAN_VERSION}.tar.gz"
readonly NETCDF_FORTRAN_SHA256="40b534e0c81b853081c67ccde095367bd8a5eead2ee883431331674e7aa9509f"
readonly MIN_FREE_DISK_GB=1
readonly MIN_RAM_GB=2
readonly PROGRAMS="gfortran gcc make autoreconf autoconf automake libtoolize pkg-config git curl tar nc-config"

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
readonly script_dir

# Commits of tags this recipe was prepared for (git ls-remote, 2026-12-13). Other tags are
# resolved with git ls-remote at build time.
known_commit() {
    case $1 in
        v2.4.1) echo 850d3535123ef46a10bd48c8021b58b91e0b3daa ;;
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

# Free GB on the file system of the nearest existing directory of $1 (empty if unknown).
free_gb() {
    local dir=$1 kb
    while [[ ! -d $dir ]]; do
        dir=$(dirname -- "$dir")
    done
    kb=$(df -Pk -- "$dir" 2> /dev/null | awk 'NR == 2 {print $4}' || true)
    if [[ $kb =~ ^[0-9]+$ ]]; then
        echo $((kb / 1024 / 1024))
    fi
}

sha256_of() {
    if command -v sha256sum > /dev/null; then
        sha256sum -- "$1" | awk '{print $1}'
    else
        shasum -a 256 -- "$1" | awk '{print $1}'
    fi
}

usage() {
    cat << EOF
Usage: ${0##*/} --prefix DIR [--tag TAG] [--jobs N] [--check] [--help]

Build the Deltares SFINCS engine natively from the public source code of
github.com/Deltares/SFINCS (GPL-3.0), with OpenMP and the shared library, into DIR:
  DIR/bin/sfincs        the executable: set HYDRAULIK_SFINCS_EXE to it
  DIR/lib/libsfincs.so  the library of the coupling, found beside DIR/bin/sfincs
netCDF-Fortran $NETCDF_FORTRAN_VERSION is built into DIR first.

Options:
  --prefix DIR   install directory (required; created when missing, no spaces)
  --tag TAG      SFINCS release tag to build (default: $DEFAULT_TAG)
  --jobs N       parallel jobs of the netCDF-Fortran build (default: the CPUs, here
                 $(cpu_count)); SFINCS itself always builds with one job
  --check        print every step and exit without executing anything; alias: --dry-run
  -h, --help     show this help and exit

Needs gfortran and gcc, make, the autotools (autoconf, automake, libtool), pkg-config, git,
curl, tar and the netCDF-C development files (nc-config), about $MIN_FREE_DISK_GB GB of free
disk and a few minutes. The sources and the build log go to the current directory.
See NOTES.txt next to this script.
EOF
}

prefix=
tag=$DEFAULT_TAG
jobs=
check=0

while (($#)); do
    case $1 in
        --prefix)
            (($# >= 2)) || die "--prefix needs a value"
            prefix=$2
            shift 2
            ;;
        --prefix=*)
            prefix=${1#*=}
            shift
            ;;
        --tag)
            (($# >= 2)) || die "--tag needs a value"
            tag=$2
            shift 2
            ;;
        --tag=*)
            tag=${1#*=}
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

[[ -n $prefix ]] || die "--prefix is required: the directory that receives bin/sfincs and lib/libsfincs.so (see --help)"
case $prefix in
    /*) ;;
    *) prefix="$PWD/$prefix" ;;
esac
[[ $prefix != *[[:space:]]* ]] || die "the prefix must not contain spaces, the autotools cannot install there: '$prefix'"
[[ $tag =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || die "invalid tag: '$tag'"
if [[ -z $jobs ]]; then
    jobs=$(cpu_count)
fi
[[ $jobs =~ ^[1-9][0-9]*$ ]] || die "--jobs must be a positive integer, got '$jobs'"

if [[ $(uname -s) == Darwin ]]; then
    library_name=libsfincs.dylib
else
    library_name=libsfincs.so
fi

if commit=$(known_commit "$tag"); then
    commit_note="pinned in this script; checked again after cloning"
else
    commit=
    commit_note="resolved at build time with: git ls-remote --tags $SFINCS_REPO_URL refs/tags/$tag 'refs/tags/$tag^{}'"
fi

work_dir="$PWD/sfincs-build-${tag}"
log_file="$PWD/sfincs-build-${tag}.log"
exe="$prefix/bin/sfincs"
library="$prefix/lib/$library_name"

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

qext_note() {
    if [[ $tag == "$DEFAULT_TAG" ]]; then
        echo "    export HYDRAULIK_SFINCS_QEXT_UNIT=ms   # model couple: qext of $tag is in m/s"
    else
        echo "    # model couple: set HYDRAULIK_SFINCS_QEXT_UNIT to the unit of qext of $tag,"
        echo "    # ms up to v2.4.1, m3s since SFINCS pull request 355"
    fi
}

print_plan() {
    local mode=$1
    local ram cpus program where
    ram=$(ram_gib)
    cpus=$(cpu_count)
    echo "SFINCS build ($mode)"
    echo "  SFINCS source  : $SFINCS_REPO_URL, tag $tag"
    echo "  Commit         : ${commit:-<to be resolved>} ($commit_note)"
    echo "  Configuration  : gfortran -O3 with OpenMP, --disable-openacc, --enable-shared"
    echo "  Install prefix : $prefix"
    echo "                   $exe, $library"
    echo "  Work directory : $work_dir (sources and build trees)"
    echo "  Build log      : $log_file"
    echo "  Parallel jobs  : $jobs for netCDF-Fortran, 1 for SFINCS (this machine: $cpus CPUs, ${ram} GiB RAM)"
    echo
    echo "Step 1. Preflight checks:"
    echo "    programs on PATH:"
    for program in $PROGRAMS; do
        where=$(command -v "$program" || echo MISSING)
        printf '      %-11s %s\n' "$program" "$where"
    done
    echo "    netCDF-C >= 4 known to pkg-config (pkg-config --exists 'netcdf >= 4')"
    echo "    >= $MIN_FREE_DISK_GB GB free under the current directory and the prefix; >= $MIN_RAM_GB GiB RAM"
    echo "Step 2. Resolve the commit of $tag: ${commit:-git ls-remote (see above)}"
    echo "Step 3. netCDF-Fortran $NETCDF_FORTRAN_VERSION into the prefix (skipped when $prefix/lib already has libnetcdff):"
    show curl -fsSL -o "$work_dir/netcdf-fortran-$NETCDF_FORTRAN_VERSION.tar.gz" "$NETCDF_FORTRAN_URL"
    echo "    sha256 $NETCDF_FORTRAN_SHA256 checked; then in $work_dir/netcdf-fortran-$NETCDF_FORTRAN_VERSION:"
    echo "    CPPFLAGS=\"\$(nc-config --cflags)\" LDFLAGS=\"-L\$(nc-config --libdir)\" ./configure --prefix=$prefix --disable-static"
    show make -j "$jobs"
    show make install
    echo "Step 4. SFINCS $tag:"
    show git clone --depth 1 --branch "$tag" "$SFINCS_REPO_URL" "$work_dir/SFINCS"
    echo "    the commit checked; then in $work_dir/SFINCS/source:"
    show autoreconf -ivf
    echo "    PKG_CONFIG_PATH=$prefix/lib/pkgconfig FCFLAGS=\"-O3 -fopenmp -I$prefix/include\" \\"
    echo "      LDFLAGS=\"-L$prefix/lib -Wl,-rpath,$prefix/lib\" \\"
    echo "      ./configure --prefix=$prefix --disable-openacc --enable-shared"
    echo "    make           # one job: the Makefile does not order the Fortran modules"
    show make install
    echo "Step 5. Check: $exe prints its Build-Revision in an empty directory, $library exists,"
    echo "    and ldd finds every library of both"
    echo "Step 6. Provenance: $prefix/share/hydraulik/BUILD-INFO.txt and this recipe in"
    echo "    $prefix/share/hydraulik/recipe/"
    echo
    echo "Estimates: about 250 MB in the work directory and 10 MB in the prefix; a few minutes."
    echo
    echo "Use it afterwards:"
    echo "    export HYDRAULIK_SFINCS_EXE=$exe"
    echo "    hydraulik engines check   # finds SFINCS and, beside it, $library"
    qext_note
}

if ((check)); then
    print_plan "dry run: nothing is executed"
    exit 0
fi

# The sources and the build log go to the current directory; the recipe directory (inside
# the installed Hydraulik package) is never written to.
if [[ $PWD -ef $script_dir ]]; then
    die "run this script from another directory: the sources and the build log go to the current directory, not into the recipe ($script_dir)"
fi

if [[ $tag != "$DEFAULT_TAG" ]]; then
    warn "this recipe was prepared for $DEFAULT_TAG; $tag may need other flags (compare source/README.md of that tag)"
fi

mkdir -p -- "$work_dir"
exec > >(tee -a -- "$log_file") 2>&1

print_plan "starting"
echo

echo "== Step 1. Preflight checks"
missing=
for program in $PROGRAMS; do
    command -v "$program" > /dev/null || missing+=" $program"
done
if ! command -v sha256sum > /dev/null && ! command -v shasum > /dev/null; then
    missing+=" sha256sum"
fi
if [[ -n $missing ]]; then
    die "missing programs:$missing (Debian or Ubuntu: sudo apt install gfortran gcc make autoconf automake libtool pkg-config git curl libnetcdf-dev; see NOTES.txt)"
fi
pkg-config --exists 'netcdf >= 4' ||
    die "pkg-config knows no netCDF-C >= 4: install its development files (libnetcdf-dev, netcdf-devel, or Homebrew's netcdf)"
echo "gfortran : $(gfortran -dumpfullversion 2> /dev/null || gfortran -dumpversion)"
echo "netCDF-C : $(nc-config --version)"
for place in "$PWD" "$prefix"; do
    free=$(free_gb "$place")
    if [[ -z $free ]]; then
        warn "could not measure the free disk space under $place; make sure ${MIN_FREE_DISK_GB} GB are free"
    elif ((free < MIN_FREE_DISK_GB)); then
        die "only ${free} GB free under $place; the build needs at least ${MIN_FREE_DISK_GB} GB"
    else
        echo "free disk under $place: ${free} GB"
    fi
done
ram=$(ram_gib)
if ((ram > 0 && ram < MIN_RAM_GB)); then
    warn "only ${ram} GiB RAM; gfortran may run out of memory on the largest SFINCS sources"
fi

echo "== Step 2. Resolve the commit of $tag"
if [[ -z $commit ]]; then
    refs=$(git ls-remote --tags "$SFINCS_REPO_URL" "refs/tags/$tag" "refs/tags/$tag^{}") ||
        die "git ls-remote failed for $SFINCS_REPO_URL"
    commit=$(awk -v ref="refs/tags/$tag^{}" '$2 == ref {print $1}' <<< "$refs")
    if [[ -z $commit ]]; then
        commit=$(awk -v ref="refs/tags/$tag" '$2 == ref {print $1}' <<< "$refs")
    fi
    [[ -n $commit ]] || die "tag $tag not found in $SFINCS_REPO_URL"
fi
echo "$tag -> $commit"

echo "== Step 3. netCDF-Fortran $NETCDF_FORTRAN_VERSION"
mkdir -p -- "$prefix"
if [[ -e $prefix/lib/libnetcdff.so || -e $prefix/lib/libnetcdff.dylib ]]; then
    echo "libnetcdff is already in $prefix/lib; skipped"
else
    archive="$work_dir/netcdf-fortran-$NETCDF_FORTRAN_VERSION.tar.gz"
    if [[ ! -f $archive ]]; then
        show curl -fsSL -o "$archive.part" "$NETCDF_FORTRAN_URL"
        curl -fsSL -o "$archive.part" "$NETCDF_FORTRAN_URL"
        mv -- "$archive.part" "$archive"
    fi
    actual=$(sha256_of "$archive")
    [[ $actual == "$NETCDF_FORTRAN_SHA256" ]] ||
        die "the sha256 of $archive is $actual, not $NETCDF_FORTRAN_SHA256; remove the file to download it again"
    rm -rf -- "$work_dir/netcdf-fortran-$NETCDF_FORTRAN_VERSION"
    tar -xzf "$archive" -C "$work_dir"
    (
        cd -- "$work_dir/netcdf-fortran-$NETCDF_FORTRAN_VERSION"
        CPPFLAGS="$(nc-config --cflags)" LDFLAGS="-L$(nc-config --libdir)" \
            ./configure --prefix="$prefix" --disable-static
        make -j "$jobs"
        make install
    )
fi

echo "== Step 4. SFINCS $tag"
source_dir="$work_dir/SFINCS"
if [[ -d $source_dir/.git ]]; then
    echo "reusing the clone in $source_dir"
else
    show git clone --depth 1 --branch "$tag" "$SFINCS_REPO_URL" "$source_dir"
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$tag" "$SFINCS_REPO_URL" "$source_dir"
fi
head=$(git -C "$source_dir" rev-parse HEAD)
[[ $head == "$commit" ]] || die "$source_dir is at $head, not at $commit ($tag); remove it and start again"
(
    cd -- "$source_dir/source"
    autoreconf -ivf
    PKG_CONFIG_PATH="$prefix/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}" \
        FCFLAGS="-O3 -fopenmp -I$prefix/include" \
        LDFLAGS="-L$prefix/lib -Wl,-rpath,$prefix/lib" \
        ./configure --prefix="$prefix" --disable-openacc --enable-shared
    # One job: the Makefile does not order the Fortran modules (toml-f fails with -j2).
    make
    make install
)

echo "== Step 5. Check"
[[ -x $exe ]] || die "the build did not install $exe"
[[ -f $library ]] || die "the build did not install $library (was --enable-shared dropped?)"
probe=$(mktemp -d)
banner=$(cd -- "$probe" && "$exe" 2>&1 || true)
rm -rf -- "$probe"
revision=$(sed -n 's/^Build-Revision: *\$Rev: *//p' <<< "$banner")
[[ -n $revision ]] || die "$exe printed no Build-Revision in an empty directory"
echo "$exe: Build-Revision $revision"
if command -v ldd > /dev/null; then
    if ldd "$exe" "$library" | grep 'not found'; then
        die "ldd cannot find a library of $exe or $library"
    fi
    echo "ldd finds every library of $exe and $library"
fi

echo "== Step 6. Provenance"
info_dir="$prefix/share/hydraulik"
mkdir -p -- "$info_dir/recipe"
cp -- "$script_dir/build-sfincs.sh" "$script_dir/NOTES.txt" "$info_dir/recipe/"
cat > "$info_dir/BUILD-INFO.txt" << INFO
SFINCS repository : $SFINCS_REPO_URL
SFINCS tag        : $tag
SFINCS commit     : $commit
Build-Revision    : $revision
netCDF-Fortran    : $NETCDF_FORTRAN_VERSION ($NETCDF_FORTRAN_URL, sha256 $NETCDF_FORTRAN_SHA256)
netCDF-C          : $(nc-config --version)
Compiler          : $(gfortran --version | head -n 1)
Configure         : --prefix=$prefix --disable-openacc --enable-shared, FCFLAGS=-O3 -fopenmp
Built             : $(date -u +%Y-%m-%dT%H:%M:%SZ) on $(uname -srm)
Recipe            : Hydraulik (MIT), see recipe/ next to this file
INFO
echo "wrote $info_dir/BUILD-INFO.txt and $info_dir/recipe/"

echo
echo "Built SFINCS $tag (commit $commit) into $prefix:"
echo "    $exe"
echo "    $library"
echo "Tell Hydraulik where it is:"
echo "    export HYDRAULIK_SFINCS_EXE=$exe"
echo "    hydraulik engines check"
qext_note
echo "The sources and build trees stay in $work_dir; remove the directory when you no longer need it."

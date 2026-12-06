# Batsim / SimGrid validation stack — verified build recipe

Built on this machine without a prior install. Versions and commands are the ones
that worked; reproduce in this order.

## 1. Dependencies (root once)

```bash
sudo apt-get install -y build-essential cmake git libboost-all-dev rapidjson-dev \
  libhiredis-dev libev-dev libpugixml-dev libdocopt-dev
```

`libzmq3-dev` is **not installable** here (comerr-dev conflict on Ubuntu 22.04), so
ZeroMQ is built from source.

## 2. ZeroMQ 4.3.4 -> /home/namkhanh/opt/zmq

```bash
curl -L -o zmq.tar.gz https://github.com/zeromq/libzmq/releases/download/v4.3.4/zeromq-4.3.4.tar.gz
tar xzf zmq.tar.gz && cd zeromq-4.3.4
cmake -S . -B build -DCMAKE_INSTALL_PREFIX=/home/namkhanh/opt/zmq \
      -DWITH_LIBSODIUM=OFF -DENABLE_DRAFTS=OFF -DBUILD_TESTS=OFF
cmake --build build -j16 && cmake --install build
```

## 3. redox (C++ client, header + lib) -> /usr/local

```bash
git clone --depth 1 https://github.com/hmartiro/redox && cd redox
cmake -S . -B build -DCMAKE_INSTALL_PREFIX=/usr/local
cmake --build build -j8 && sudo cmake --install build     # lib lands in /usr/local/lib64
```

## 4. intervalset -> /home/namkhanh/opt/intervalset

```bash
git clone --depth 1 https://framagit.org/batsim/intervalset.git && cd intervalset
export PATH=/home/namkhanh/miniconda3/bin:$PATH   # meson/ninja
meson setup build --prefix=/home/namkhanh/opt/intervalset
ninja -C build && ninja -C build install
```

## 5. pkg-config shims (redox, docopt, intervalset, no .pc shipped)

`/home/namkhanh/opt/pkgconfig/*.pc` — already created here. Export:

```bash
export PKG_CONFIG_PATH=/home/namkhanh/opt/pkgconfig:/home/namkhanh/opt/simgrid-3.35/lib/pkgconfig:/home/namkhanh/opt/zmq/lib/pkgconfig
```

## 6. SimGrid 3.35 (C++) -> /home/namkhanh/opt/simgrid-3.35

```bash
curl -L -o simgrid.tar.gz https://github.com/simgrid/simgrid/archive/refs/tags/v3.35.tar.gz
tar xzf simgrid.tar.gz && cd simgrid-3.35
cmake -S . -B build -DCMAKE_INSTALL_PREFIX=/home/namkhanh/opt/simgrid-3.35 \
  -DCMAKE_BUILD_TYPE=Release -Denable_documentation=OFF -Denable_java=OFF \
  -Denable_python=OFF -Denable_lua=OFF -Denable_ns3=OFF
cmake --build build -j16 && cmake --install build
```

## 7. Batsim 4.2.1 (v3.1.0 does not build against SimGrid 3.35)

```bash
git clone --depth 1 -b v4.2.1 https://github.com/oar-team/batsim.git && cd batsim
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
LIBRARY_PATH=/home/namkhanh/opt/simgrid-3.35/lib:/home/namkhanh/opt/zmq/lib:/home/namkhanh/opt/intervalset/lib/x86_64-linux-gnu \
  cmake --build build -j16
```

## 8. Run

```bash
export LD_LIBRARY_PATH=/usr/local/lib64:/home/namkhanh/opt/simgrid-3.35/lib:/home/namkhanh/opt/zmq/lib:/home/namkhanh/opt/intervalset/lib/x86_64-linux-gnu
python3.10 validation/batsim/gen.py                     # platform + workloads
python3.10 validation/batsim/run_pair.py --workload near_budget --policy yield --port 28300
```

The decision process is `sched.py` (JSON over ZeroMQ, epoch quota). Python deps:
`pyzmq` (install with the interpreter used to run `sched.py`).

## 9. What this stack proves

Batsim owns submission, execution and completion; the scheduler only decides. A job
of cost `c` core-seconds gets a `parallel_homogeneous` profile with
`cpu = c / 0.001` and one resource, so one resource is a 0.001-core slot and one
epoch is one time unit. The 24-slot platform therefore models `P_opt = 0.024` core.

# Stage 3 — Docker Host Verification

**Result: BLOCKED.** No container could be built or run in this environment. This is a kernel-level
restriction, not a configuration mistake, and it is now characterised precisely enough that the same
blocker will not waste time in a future environment.

## 1. What exists (probed 2026-11-16)

```
$ docker --version        → Docker version 29.1.3, build 29.1.3-0ubuntu3~24.04.2
$ dockerd --version       → Docker version 29.1.3 (daemon binary present)
$ containerd --version    → containerd github.com/containerd/containerd/v2 2.2.1
$ runc --version          → runc 1.3.4-0ubuntu1~24.04.1
$ docker info             → permission denied while trying to connect to the docker API at
                            unix:///var/run/docker.sock
$ ls -l /var/run/docker.sock → srw-rw---- root docker
$ id                      → uid=76412635(fb48c703…) gid=1001(freebuff)   (not in group docker)
$ grep NoNewPrivs /proc/self/status → NoNewPrivs: 1
$ sudo -n true            → sudo: The "no new privileges" flag is set, which prevents sudo from
                            running as root.
```

Client, daemon and runtime binaries are all installed; nothing gives this account the privilege to use
them.

## 2. Rootless attempts (the documented escape hatch)

| Attempt | Command | Result |
|---|---|---|
| User namespaces | `unshare -Ur true` | **OK** — `max_user_namespaces = 63953` |
| FUSE available | `ls -l /dev/fuse` | present (`crw-rw-rw-`), so fuse-overlayfs storage would be possible |
| subuid/subgid range for this account | `grep $(id -un) /etc/subuid` | **none** — only `ubuntu` and `freebuff-git` have ranges; `newuidmap`/`newgidmap` are not installed, so only a single-uid mapping is possible |
| Private cgroup2 hierarchy | `unshare -Ur -m -C … ; mount -t cgroup2 cgroup2 /tmp/cg` | **FAILED** — `mount: /tmp/cg: cannot mount cgroup2 read-only` |
| OCI container, unprivileged | `runc --rootless=true run probe` (busybox rootfs pulled from Docker Hub) | **FAILED** — `unable to get cgroup freezer state: openat2 /sys/fs/cgroup/freebuff/probe/cgroup.freeze: permission denied`; with a bind-mounted cgroup: `no cgroup mount found in mountinfo` |
| Nested daemon | `unshare -Ur -m -n ; dockerd --storage-driver=vfs --iptables=false …` | **FAILED** — `failed to load listeners: can't create unix socket /var/run/docker.sock: permission denied` (no delegated cgroup, so containers would not start even if the socket were moved) |
| KVM fallback | `ls -l /dev/kvm` | present but **not readable/writable** by this account → no micro-VM workaround |

`/sys/fs/cgroup` is mounted `dr-xr-xr-x root root` and a write probe returns
`Permission denied`; cgroup v2 delegation is not available. Every container runtime needs to create a
cgroup per container, so this single fact blocks both `runc` and `dockerd`, rootless or not.

**Conclusion:** image build and container execution are impossible here. This is the same blocker
Phase 7 recorded, now with the exact failing syscalls.

## 3. What *was* verified instead

| Check | Result |
|---|---|
| Developer stack parses | ✅ `docker compose -f backend/docker-compose.yml config` (with `POSTGRES_PASSWORD`) |
| Developer stack fails closed without `POSTGRES_PASSWORD` | ✅ `required variable POSTGRES_PASSWORD is missing a value` |
| Production stack parses | ✅ `docker compose --env-file … -f deploy/docker-compose.prod.yml config` → 121 lines, services `api`, `web`, `edge` |
| Production stack fails closed without `API_IMAGE` / `APP_DOMAIN` | ✅ `required variable API_IMAGE is missing a value: set API_IMAGE to the released backend image…` |
| Backend image spec: non-root, healthcheck, pinned base | ✅ reviewed (`USER airfare`, uid 10001, `HEALTHCHECK /ready`) |
| Frontend image | ✅ **new file created** — CI referenced `frontend/Dockerfile`, which did not exist |
| Bootstrap script syntax | ✅ `bash -n deploy/bootstrap-host.sh`; refuses to run as non-root (exit 1, clear message) |
| Pinned Docker versions actually published | ✅ all five pins found verbatim in Docker's `noble/stable` `Packages` index |
| Repository key pin | ✅ `DOCKER_GPG_SHA256` equals the SHA-256 of the published `download.docker.com/linux/ubuntu/gpg` |
| Local-host compose (prod + local override) | ✅ `docker compose config` → 121 lines, `Caddyfile.local` mounted, `APP_DOMAIN=localhost` |
| Image build / container start / volume persistence / restart / graceful shutdown | ⛔ **NOT RUN — BLOCKED** |

## 4. Reproduction commands (for a Docker-enabled host)

```bash
git clone <repo> && cd <repo>
# 1. developer stack (PostgreSQL included)
cp backend/.env.example backend/.env && $EDITOR backend/.env      # set POSTGRES_PASSWORD, API_KEY
docker compose -f backend/docker-compose.yml up -d --build
docker compose -f backend/docker-compose.yml ps                   # expect db healthy, api healthy
docker compose -f backend/docker-compose.yml exec -T api curl -fsS localhost:8000/ready

# 2. the checks that are still NOT RUN anywhere
docker compose -f backend/docker-compose.yml logs --tail=50 api           # structured JSON lines
docker compose -f backend/docker-compose.yml restart api db                # then re-query history
docker compose -f backend/docker-compose.yml exec -T db psql -U airfare -c 'select count(*) from prediction_history'
docker compose -f backend/docker-compose.yml stop -t 30 api                # graceful shutdown
docker exec $(docker compose -f backend/docker-compose.yml ps -q api) id -un   # expect: airfare (non-root)
```

Acceptance criteria for Stage 3 on a real host: both services reach `healthy`; `curl /ready` → 200;
a prediction written before `restart` is still listed afterwards; logs are JSON with `request_id`;
`SIGTERM` stops the API within the 30 s grace window; the container user is not `root`.
